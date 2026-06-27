"""Skill-based validation pass for AML investigations."""

from __future__ import annotations

import getpass
import json
import re
import uuid
from pathlib import Path
from typing import Any, TypeVar

from aieng.agent_evals.async_client_manager import AsyncClientManager
from aieng.agent_evals.adk_model import build_adk_model, close_adk_model_clients
from aieng.agent_evals.langfuse import init_tracing
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.skills import load_skill_from_dir
from google.adk.skills import models as skill_models
from google.adk.tools.skill_toolset import SkillToolset
from google.genai import types
from google.genai.types import AutomaticFunctionCallingConfig, GenerateContentConfig, HttpOptions, ThinkingConfig
from pydantic import BaseModel

from .models import (
    CandidateSkillAssessment,
    InvestigationEvidenceBundle,
    ValidatedInvestigationDecision,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = PROJECT_ROOT / "skills" / "aml_patterns"
PER_CANDIDATE_VALIDATION_PROMPT_PATH = PROJECT_ROOT / "prompts" / "investigator_per_candidate_validation_prompt.md"
FINAL_CANDIDATE_SELECTION_PROMPT_PATH = PROJECT_ROOT / "prompts" / "investigator_final_candidate_selection_prompt.md"
DEFAULT_CANDIDATE_ASSESSMENT_NAME = "AmlCandidateSkillAssessmentAgent"
DEFAULT_COMPARISON_NAME = "AmlSkillComparisonAgent"

_TModel = TypeVar("_TModel", bound=BaseModel)


def _load_prompt(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Skill validation prompt file not found: {path}")
    return path.read_text(encoding="utf-8").strip()


def _create_llm_agent(
    *,
    name: str,
    description: str,
    instructions: str,
    output_schema: type[BaseModel],
    timeout_sec: int | None,
    enable_tracing: bool,
    tools: list[Any] | None = None,
) -> LlmAgent:
    client_manager = AsyncClientManager.get_instance()

    if enable_tracing:
        init_tracing(service_name=name)

    return LlmAgent(
        name=name,
        description=description,
        model=build_adk_model(client_manager.configs.default_evaluator_model, client_manager.configs),
        instruction=instructions,
        tools=tools or [],
        generate_content_config=GenerateContentConfig(
            http_options=HttpOptions(timeout=timeout_sec * 1000) if timeout_sec is not None else None,
            temperature=0.0,
            automatic_function_calling=AutomaticFunctionCallingConfig(maximum_remote_calls=20),
            thinking_config=ThinkingConfig(include_thoughts=False),
        ),
        output_schema=output_schema,
    )


def create_candidate_skill_assessment_agent(
    name: str = DEFAULT_CANDIDATE_ASSESSMENT_NAME,
    *,
    skill: skill_models.Skill,
    instructions: str | None = None,
    timeout_sec: int | None = None,
    enable_tracing: bool = True,
) -> LlmAgent:
    """Create the per-candidate agent."""
    base_prompt = _load_prompt(PER_CANDIDATE_VALIDATION_PROMPT_PATH)
    skill_toolset = SkillToolset(skills=[skill])

    return _create_llm_agent(
        name=name,
        description="Assesses one AML candidate pattern against its matching local skill using ADK skill tools.",
        instructions=instructions or base_prompt,
        output_schema=CandidateSkillAssessment,
        timeout_sec=timeout_sec,
        enable_tracing=enable_tracing,
        tools=[skill_toolset],
    )


def create_skill_comparison_agent(
    name: str = DEFAULT_COMPARISON_NAME,
    *,
    instructions: str | None = None,
    timeout_sec: int | None = None,
    enable_tracing: bool = True,
) -> LlmAgent:
    """Create the final comparison agent that chooses among candidate assessments."""
    base_prompt = _load_prompt(FINAL_CANDIDATE_SELECTION_PROMPT_PATH)

    return _create_llm_agent(
        name=name,
        description="Compares audited AML candidate skill assessments and returns the final decision.",
        instructions=instructions or base_prompt,
        output_schema=ValidatedInvestigationDecision,
        timeout_sec=timeout_sec,
        enable_tracing=enable_tracing,
    )


async def validate_with_skills(
    *,
    evidence_bundle: InvestigationEvidenceBundle,
    skills: list[skill_models.Skill] | None = None,
    timeout_sec: int | None = None,
) -> ValidatedInvestigationDecision:
    """Run auditable skill validation: load candidate skills, assess each one, then compare."""
    if evidence_bundle.candidate_patterns is None:
        evidence_bundle = evidence_bundle.model_copy(update={"candidate_patterns": []})

    resolved_skills = skills or load_candidate_skills(evidence_bundle.candidate_patterns)
    if not resolved_skills:
        raise RuntimeError("Skill validation requires at least one native ADK skill.")

    candidate_assessments: list[CandidateSkillAssessment] = []
    for skill in resolved_skills:
        candidate_assessments.append(
            await _assess_candidate_skill(
                evidence_bundle=evidence_bundle,
                skill=skill,
                timeout_sec=timeout_sec,
            )
        )

    return await _compare_candidate_assessments(
        evidence_bundle=evidence_bundle,
        candidate_assessments=candidate_assessments,
        timeout_sec=timeout_sec,
    )


async def _assess_candidate_skill(
    *,
    evidence_bundle: InvestigationEvidenceBundle,
    skill: skill_models.Skill,
    timeout_sec: int | None,
) -> CandidateSkillAssessment:
    agent = create_candidate_skill_assessment_agent(skill=skill, timeout_sec=timeout_sec)
    payload = {
        "evidence_bundle": _single_candidate_evidence_bundle(
            evidence_bundle=evidence_bundle,
            skill=skill,
        ).model_dump(mode="json"),
        "candidate_skill": {
            "skill_name": skill.name,
        },
    }
    raw_output = await _run_agent_with_payload(
        agent=agent,
        payload=payload,
        app_name="aml_candidate_skill_assessment",
    )
    assessment = _parse_candidate_assessment(raw_output)
    if not assessment.pattern:
        assessment = assessment.model_copy(update={"pattern": _pattern_from_skill(skill)})
    return assessment


async def _compare_candidate_assessments(
    *,
    evidence_bundle: InvestigationEvidenceBundle,
    candidate_assessments: list[CandidateSkillAssessment],
    timeout_sec: int | None,
) -> ValidatedInvestigationDecision:
    agent = create_skill_comparison_agent(timeout_sec=timeout_sec)
    payload = {
        "evidence_bundle": evidence_bundle.model_dump(mode="json"),
        "candidate_assessments": [assessment.model_dump(mode="json") for assessment in candidate_assessments],
    }
    raw_output = await _run_agent_with_payload(
        agent=agent,
        payload=payload,
        app_name="aml_skill_comparison",
    )
    return _parse_validated_decision(
        raw_output,
        evidence_bundle=evidence_bundle,
        candidate_assessments=candidate_assessments,
    )


async def _run_agent_with_payload(
    *,
    agent: LlmAgent,
    payload: dict[str, object],
    app_name: str,
) -> str:
    runner = Runner(
        app_name=app_name,
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )

    final_text: str | None = None
    try:
        message = types.Content(
            parts=[types.Part(text=json.dumps(payload, ensure_ascii=False, indent=2))],
            role="user",
        )
        async for event in runner.run_async(
            session_id=str(uuid.uuid4()),
            user_id=getpass.getuser(),
            new_message=message,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(part.text or "" for part in event.content.parts if part.text)
    finally:
        try:
            await runner.close()
        finally:
            await close_adk_model_clients(agent)

    if not final_text:
        raise RuntimeError(f"{agent.name} returned no final response text.")

    return final_text


def load_candidate_skills(
    patterns: list[str],
    *,
    skill_root: Path = SKILL_ROOT,
) -> list[skill_models.Skill]:
    """Load candidate skills directly through ADK's native skill loader."""
    skills: list[skill_models.Skill] = []
    seen: set[str] = set()
    for pattern in patterns:
        skill_name = _skill_name_from_pattern(pattern)
        if not skill_name or skill_name in seen:
            continue
        seen.add(skill_name)
        skill_dir = skill_root / skill_name
        if not (skill_dir / "SKILL.md").exists():
            continue
        skills.append(load_skill_from_dir(skill_dir))
    return skills
def _single_candidate_evidence_bundle(
    *,
    evidence_bundle: InvestigationEvidenceBundle,
    skill: skill_models.Skill,
) -> InvestigationEvidenceBundle:
    pattern = _pattern_from_skill(skill)
    matching_candidates = [
        candidate
        for candidate in (evidence_bundle.candidate_patterns or [])
        if _pattern_text(candidate) == pattern
    ]
    if not matching_candidates:
        matching_candidates = [pattern]

    return evidence_bundle.model_copy(
        update={
            "candidate_patterns": matching_candidates,
        }
    )


def _pattern_text(pattern: object) -> str:
    return str(getattr(pattern, "value", pattern)).strip().upper()


def _pattern_from_skill(skill: skill_models.Skill) -> str:
    return skill.name.strip().upper()


def _skill_name_from_pattern(pattern: object) -> str:
    return str(getattr(pattern, "value", pattern)).strip().lower().replace("_", "-")


def _parse_candidate_assessment(raw_output: str) -> CandidateSkillAssessment:
    return _parse_model(raw_output, CandidateSkillAssessment)


def _parse_validated_decision(
    raw_output: str,
    *,
    evidence_bundle: InvestigationEvidenceBundle | None = None,
    candidate_assessments: list[CandidateSkillAssessment] | None = None,
) -> ValidatedInvestigationDecision:
    payload = _extract_json_payload(raw_output)
    payload = _normalize_validated_decision_payload(
        payload,
        evidence_bundle=evidence_bundle,
        candidate_assessments=candidate_assessments or [],
    )
    return ValidatedInvestigationDecision.model_validate(payload)


def _parse_model(raw_output: str, model_cls: type[_TModel]) -> _TModel:
    return model_cls.model_validate(_extract_json_payload(raw_output))


def _extract_json_payload(raw_output: str) -> dict[str, Any]:
    cleaned = raw_output.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        payload = json.loads(cleaned)
    except Exception:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise
        payload = json.loads(match.group(0))

    if not isinstance(payload, dict):
        raise ValueError("Agent output must be a JSON object.")
    return payload


def _normalize_validated_decision_payload(
    payload: dict[str, Any],
    *,
    evidence_bundle: InvestigationEvidenceBundle | None,
    candidate_assessments: list[CandidateSkillAssessment],
) -> dict[str, Any]:
    normalized = dict(payload)
    first_pass_output = getattr(evidence_bundle, "first_pass_output", {}) if evidence_bundle is not None else {}
    if not isinstance(first_pass_output, dict):
        first_pass_output = {}
    best_assessment = max(candidate_assessments, key=lambda assessment: assessment.score, default=None)

    _copy_first_present(
        normalized,
        "pattern_type",
        ("final_pattern", "selected_pattern", "pattern", "predicted_pattern"),
    )
    if not normalized.get("pattern_type") and best_assessment and best_assessment.pattern:
        normalized["pattern_type"] = best_assessment.pattern
    if not normalized.get("pattern_type") and first_pass_output.get("pattern_type"):
        normalized["pattern_type"] = first_pass_output["pattern_type"]
    if not normalized.get("pattern_type"):
        normalized["pattern_type"] = "NONE"

    _copy_first_present(
        normalized,
        "summary_narrative",
        ("summary", "narrative", "final_rationale", "rationale", "explanation", "reason", "decision_rationale"),
    )
    if not normalized.get("summary_narrative") and first_pass_output.get("summary_narrative"):
        normalized["summary_narrative"] = first_pass_output["summary_narrative"]
    if not normalized.get("summary_narrative"):
        normalized["summary_narrative"] = (
            f"Skill validation selected {normalized['pattern_type']} based on the candidate assessment scores."
        )

    if "is_laundering" not in normalized or normalized.get("is_laundering") is None:
        first_pass_is_laundering = first_pass_output.get("is_laundering")
        normalized["is_laundering"] = (
            first_pass_is_laundering
            if isinstance(first_pass_is_laundering, bool)
            else str(normalized["pattern_type"]).strip().upper() != "NONE"
        )

    _copy_first_present(
        normalized,
        "pattern_description",
        ("description", "pattern_rationale", "selected_pattern_rationale", "final_rationale", "rationale"),
    )
    if not normalized.get("pattern_description") and first_pass_output.get("pattern_description"):
        normalized["pattern_description"] = first_pass_output["pattern_description"]
    if not normalized.get("pattern_description"):
        rationale = best_assessment.rationale if best_assessment is not None else ""
        normalized["pattern_description"] = rationale or f"Validated {normalized['pattern_type']} decision."

    _copy_first_present(
        normalized,
        "flagged_transaction_ids",
        ("flagged_transactions", "transaction_ids", "selected_transaction_ids"),
    )
    if "flagged_transaction_ids" not in normalized and "flagged_transaction_ids" in first_pass_output:
        normalized["flagged_transaction_ids"] = first_pass_output["flagged_transaction_ids"]

    return normalized


def _copy_first_present(payload: dict[str, Any], target: str, aliases: tuple[str, ...]) -> None:
    if payload.get(target):
        return
    for alias in aliases:
        if payload.get(alias):
            payload[target] = payload[alias]
            return


__all__ = [
    "SKILL_ROOT",
    "create_candidate_skill_assessment_agent",
    "create_skill_comparison_agent",
    "load_candidate_skills",
    "validate_with_skills",
]
