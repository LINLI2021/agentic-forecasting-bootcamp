"""Skill consolidator runner helpers."""

from __future__ import annotations

import getpass
import json
import uuid
from pathlib import Path

from aieng.agent_evals.async_client_manager import AsyncClientManager
from aieng.agent_evals.adk_model import build_adk_model, close_adk_model_clients
from aieng.agent_evals.langfuse import init_tracing
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.genai.types import GenerateContentConfig, HttpOptions, ThinkingConfig

from evaluator.models import CritiqueMemoRecord

from .models import SkillDraftOutput
from .utils import safe_read_text, sanitize_token, strip_code_fences


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROMPT_PATH = PROJECT_ROOT / "prompts" / "skill_consolidator_prompt.md"


def load_base_prompt(prompt_path: Path = DEFAULT_PROMPT_PATH) -> str:
    if not prompt_path.exists():
        raise FileNotFoundError(f"Skill consolidator prompt file not found: {prompt_path}")
    prompt = safe_read_text(prompt_path).strip()
    if not prompt:
        raise ValueError(f"Skill consolidator prompt file is empty: {prompt_path}")
    return prompt


def create_skill_consolidator_agent(
    *,
    timeout_sec: int | None = None,
    instructions: str | None = None,
    enable_tracing: bool = True,
) -> LlmAgent:
    """Create the skill consolidator LLM agent."""
    client_manager = AsyncClientManager.get_instance()
    agent_instructions = instructions or load_base_prompt(DEFAULT_PROMPT_PATH)

    if enable_tracing:
        init_tracing(service_name="AmlSkillConsolidator")

    return LlmAgent(
        name="AmlSkillConsolidator",
        description="Consolidates AML critique memos into pattern-specific SKILL.md drafts.",
        model=build_adk_model(client_manager.configs.default_evaluator_model, client_manager.configs),
        instruction=agent_instructions,
        generate_content_config=GenerateContentConfig(
            http_options=HttpOptions(timeout=timeout_sec * 1000) if timeout_sec is not None else None,
            temperature=0.0,
            thinking_config=ThinkingConfig(include_thoughts=False),
        ),
        output_schema=SkillDraftOutput,
    )


async def run_skill_agent(*, prompt_text: str, timeout_sec: int, instructions: str, enable_tracing: bool) -> str:
    agent = create_skill_consolidator_agent(
        timeout_sec=timeout_sec,
        instructions=instructions,
        enable_tracing=enable_tracing,
    )
    runner = Runner(
        app_name="aml_skill_consolidator",
        agent=agent,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )

    final_text: str | None = None
    try:
        message = types.Content(parts=[types.Part(text=prompt_text)], role="user")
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
        raise RuntimeError("Skill consolidator agent returned no final response text.")
    return final_text.strip()


def build_prompt_for_pattern(
    *,
    base_prompt: str,
    pattern_type: str,
    memos: list[CritiqueMemoRecord],
) -> str:
    memo_payload = [
        {
            "memo_id": memo.memo_id,
            "case_id": memo.case_id,
            "trial_index": memo.trial_index,
            "failure_type": memo.failure_type,
            "pattern_type_expected": memo.pattern_type_expected,
            "pattern_type_predicted": memo.pattern_type_predicted,
            "evidence_summary": memo.evidence_summary,
            "root_cause_hypothesis": memo.root_cause_hypothesis,
            "recommended_fix_actions": memo.recommended_fix_actions,
            "candidate_skill_patch": memo.candidate_skill_patch,
        }
        for memo in memos
    ]

    output_schema = {
        "pattern_type": pattern_type,
        "pattern_signature": ["string"],
        "required_queries": ["string"],
        "decision_gates": ["string"],
        "false_positive_guard": ["string"],
        "false_negative_guard": ["string"],
        "evidence_packaging": ["string"],
        "common_confusions": ["string"],
    }

    return (
        f"{base_prompt.strip()}\n\n"
        "Task:\n"
        f"- Consolidate critique memos for pattern type: {pattern_type}\n"
        f"- Total memos: {len(memo_payload)}\n\n"
        "Return one JSON object with this schema:\n"
        f"{json.dumps(output_schema, indent=2)}\n\n"
        "Constraints:\n"
        "- Keep each list concise, operational, and directly useful during live investigation.\n"
        "- Include only guidance that improves laundering-pattern analysis decisions.\n"
        "- Write in plain language for non-banking specialists.\n"
        "- Avoid unexplained banking jargon; define unavoidable terms inline.\n"
        "- Avoid repeating semantically identical rules.\n"
        "- Exclude provenance/meta content (source memo IDs, generated_at, counts, dataset metadata).\n"
        "- Do not include markdown fences.\n\n"
        "Memo inputs:\n"
        f"{json.dumps(memo_payload, ensure_ascii=False, indent=2)}"
    )


def parse_skill_output(raw_output: str) -> SkillDraftOutput:
    payload = json.loads(strip_code_fences(raw_output))
    if not isinstance(payload, dict):
        raise ValueError("Skill consolidator output must be a JSON object.")
    if "false_positive_guard" not in payload and "fp_guards" in payload:
        payload["false_positive_guard"] = payload.pop("fp_guards")
    if "false_negative_guard" not in payload and "fn_guards" in payload:
        payload["false_negative_guard"] = payload.pop("fn_guards")
    return SkillDraftOutput.model_validate(payload)


def render_skill_markdown(*, pattern_type: str, draft: SkillDraftOutput) -> str:
    skill_name = _build_skill_name(pattern_type=pattern_type)
    description = _build_skill_description(pattern_type=pattern_type)
    lines: list[str] = [
        "---",
        f"name: {json.dumps(skill_name)}",
        f"description: {json.dumps(description)}",
        "---",
        "",
        f"# SKILL: {pattern_type}",
    ]

    def add_list_section(title: str, values: list[str]) -> None:
        lines.append("")
        lines.append(f"## {title}")
        if not values:
            lines.append("- (none)")
            return
        for value in values:
            lines.append(f"- {value.strip()}")

    add_list_section("Pattern Signature", draft.pattern_signature)
    add_list_section("Required Queries", draft.required_queries)
    add_list_section("Decision Gates (Must Pass)", draft.decision_gates)
    add_list_section("False Positive Guard", draft.false_positive_guard)
    add_list_section("False Negative Guard", draft.false_negative_guard)
    add_list_section("Evidence Packaging", draft.evidence_packaging)
    add_list_section("Common Confusions", draft.common_confusions)

    lines.append("")
    return "\n".join(lines)


def write_skill_package(
    *,
    skill_dir: Path,
    pattern_type: str,
    draft: SkillDraftOutput,
) -> tuple[Path, str]:
    safe_pattern = _build_skill_name(pattern_type=pattern_type)
    skill_path = (skill_dir / safe_pattern / "SKILL.md").resolve()
    already_exists = skill_path.exists()
    operation = "updated" if already_exists else "created"
    skill_path.parent.mkdir(parents=True, exist_ok=True)

    skill_path.write_text(render_skill_markdown(pattern_type=pattern_type, draft=draft), encoding="utf-8")
    return skill_path, operation


def _build_skill_name(*, pattern_type: str) -> str:
    return sanitize_token(pattern_type).lower().replace("_", "-")


def _build_skill_description(*, pattern_type: str) -> str:
    return f"Validate whether evidence supports a {pattern_type.strip().upper()} laundering pattern."
