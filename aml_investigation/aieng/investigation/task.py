"""AML investigation task wrapper used by experiment runs.

This implementation is more defensive than the original upstream task:
- it tolerates malformed model output
- it falls back to a safe structured payload instead of returning ``None``
- it emits optional debug logs for streamed ADK events and parsing paths
"""

from __future__ import annotations

import getpass
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aieng.adk_model import close_adk_model_clients
from aieng.investigation.agent import create_aml_investigation_agent
from aieng.investigation.graders._common import PATTERN_LABELS, normalize_pattern
from aieng.investigation.data import AnalystOutput
from aieng.db_manager import DbManager
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from langfuse.experiment import ExperimentItem
from investigator.models import InvestigationEvidenceBundle
from investigator.skill_validation import SKILL_ROOT, load_candidate_skills, validate_with_skills


logger = logging.getLogger(__name__)
_RELATED_PATTERN_CANDIDATES: dict[str, tuple[str, ...]] = {
    "FAN-IN": ("GATHER-SCATTER", "BIPARTITE", "RANDOM", "NONE"),
    "FAN-OUT": ("SCATTER-GATHER", "GATHER-SCATTER", "RANDOM", "NONE"),
    "GATHER-SCATTER": ("FAN-IN", "FAN-OUT", "RANDOM", "NONE"),
    "SCATTER-GATHER": ("FAN-OUT", "FAN-IN", "RANDOM", "NONE"),
    "STACK": ("CYCLE", "RANDOM", "NONE"),
    "CYCLE": ("STACK", "RANDOM", "NONE"),
    "BIPARTITE": ("FAN-IN", "FAN-OUT", "RANDOM", "NONE"),
    "RANDOM": ("NONE",),
    "NONE": ("RANDOM",),
}
_ANALYST_OUTPUT_SCHEMA = {
    "summary_narrative": "Analyst reasoning and evidence summary.",
    "is_laundering": True,
    "pattern_type": "FAN-IN | FAN-OUT | CYCLE | GATHER-SCATTER | SCATTER-GATHER | STACK | RANDOM | BIPARTITE | NONE",
    "pattern_description": "Short description of the selected pattern.",
    "flagged_transaction_ids": "comma-separated transaction IDs",
}


@dataclass(frozen=True, slots=True)
class _AgentRunSnapshot:
    """Compact result returned from one agent pass."""

    candidate_text: str


def _extract_json_object(text: str) -> str | None:
    """Extract the first JSON object substring from model text."""
    text = text.strip()
    if not text:
        return None
    if text.startswith("{") and text.endswith("}"):
        return text
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        return match.group(0)
    return None


def _fallback_output(reason: str) -> dict[str, Any]:
    """Create a safe analyst output when model text is missing or invalid."""
    return AnalystOutput(
        summary_narrative=f"No valid analyst output produced. Reason: {reason}",
        is_laundering=False,
        pattern_type="NONE",
        pattern_description="Execution fallback due to missing/invalid model output.",
        flagged_transaction_ids="",
    ).model_dump()


def _truncate_text(value: str, max_len: int = 500) -> str:
    text = value.strip()
    if len(text) <= max_len:
        return text
    return text[:max_len] + "...(truncated)"


def _attach_routing_debug(
    payload: dict[str, Any],
    *,
    routing_debug: dict[str, Any] | None,
) -> dict[str, Any]:
    if routing_debug is None:
        return payload
    merged = dict(payload)
    merged["routing_debug"] = routing_debug
    return merged


class AmlInvestigationTask:
    """Langfuse-compatible task wrapper for AML investigations."""

    def __init__(
        self,
        *,
        agent: LlmAgent | None = None,
        debug_logs: bool = False,
        enable_skill_validation: bool = True,
        skill_root: Path = SKILL_ROOT,
        skill_validator=validate_with_skills,
        validation_timeout_sec: int = 120,
        output_max_attempts: int | None = None,
        run_label: str | None = None,
    ) -> None:
        self._agent = agent or create_aml_investigation_agent()
        self._debug_logs = debug_logs
        self._enable_skill_validation = enable_skill_validation
        self._skill_root = skill_root
        self._skill_validator = skill_validator
        self._validation_timeout_sec = validation_timeout_sec
        self._output_max_attempts = output_max_attempts or _read_int_env("AML_AGENT_OUTPUT_MAX_ATTEMPTS", default=2)
        self._run_label = run_label

        self._runner = Runner(
            app_name="aml_investigation",
            agent=self._agent,
            session_service=InMemorySessionService(),
            auto_create_session=True,
        )

    def _parse_candidate_output(self, candidate_text: str, case_id: str) -> dict[str, Any] | None:
        if not candidate_text:
            return None

        try:
            parsed = AnalystOutput.model_validate_json(candidate_text).model_dump()
            if self._debug_logs:
                logger.info("[task-debug] case_id=%s parse_mode=model_validate_json success", case_id)
            return parsed
        except Exception as exc:
            if self._debug_logs:
                logger.warning("[task-debug] case_id=%s parse_mode=model_validate_json failed: %s", case_id, exc)

        try:
            extracted = _extract_json_object(candidate_text)
            if extracted:
                parsed = AnalystOutput.model_validate(json.loads(extracted)).model_dump()
                if self._debug_logs:
                    logger.info("[task-debug] case_id=%s parse_mode=extract_json_object success", case_id)
                return parsed
            parsed = AnalystOutput.model_validate(json.loads(candidate_text)).model_dump()
            if self._debug_logs:
                logger.info("[task-debug] case_id=%s parse_mode=json.loads success", case_id)
            return parsed
        except Exception as exc:
            logger.warning("Invalid analyst output JSON; parse failed for case_id=%s. Error: %s", case_id, exc)
            if self._debug_logs:
                logger.warning("[task-debug] case_id=%s candidate_text_snippet=%s", case_id, _truncate_text(candidate_text))
            return None

    async def _run_agent_once(
        self,
        *,
        user_message_text: str,
        session_id: str,
        case_id: str,
        pass_label: str,
    ) -> _AgentRunSnapshot:
        message = types.Content(parts=[types.Part(text=user_message_text)], role="user")

        final_text: str | None = None
        last_seen_text: str | None = None
        event_count = 0
        final_event_seen = False
        text_part_count = 0
        other_part_types: set[str] = set()
        started = time.perf_counter()

        if self._debug_logs:
            logger.info(
                "[task-debug] case_id=%s session_id=%s pass=%s input_chars=%d",
                case_id,
                session_id,
                pass_label,
                len(user_message_text),
            )

        async for event in self._runner.run_async(
            session_id=session_id,
            user_id=getpass.getuser(),
            new_message=message,
        ):
            event_count += 1
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "text", None):
                        text_part_count += 1
                    else:
                        other_part_types.add(type(part).__name__)

                text_parts = [part.text or "" for part in event.content.parts if getattr(part, "text", None)]
                joined = "".join(text_parts).strip()
                if joined:
                    last_seen_text = joined
                if event.is_final_response() and joined:
                    final_text = joined
            if event.is_final_response():
                final_event_seen = True

            if self._debug_logs and (event_count <= 3 or event_count % 25 == 0 or event.is_final_response()):
                parts_len = len(event.content.parts) if event.content and event.content.parts else 0
                logger.info(
                    "[task-debug] case_id=%s pass=%s event=%d final=%s parts=%d last_text_chars=%d",
                    case_id,
                    pass_label,
                    event_count,
                    event.is_final_response(),
                    parts_len,
                    len(last_seen_text or ""),
                )

        elapsed_sec = time.perf_counter() - started
        candidate_text = (final_text or last_seen_text or "").strip()
        if self._debug_logs:
            logger.info(
                "[task-debug] case_id=%s pass=%s done elapsed=%.2fs events=%d final_event_seen=%s text_parts=%d "
                "other_parts=%s final_text_chars=%d candidate_chars=%d",
                case_id,
                pass_label,
                elapsed_sec,
                event_count,
                final_event_seen,
                text_part_count,
                sorted(other_part_types),
                len(final_text or ""),
                len(candidate_text),
            )
        return _AgentRunSnapshot(candidate_text=candidate_text)

    async def _run_agent_until_parsed(
        self,
        *,
        user_message_text: str,
        case_id: str,
        pass_label: str,
    ) -> tuple[_AgentRunSnapshot, dict[str, Any] | None]:
        prompt_text = user_message_text
        last_snapshot = _AgentRunSnapshot(candidate_text="")
        for attempt in range(1, self._output_max_attempts + 1):
            attempt_label = pass_label if attempt == 1 else f"{pass_label}-retry-{attempt}"
            snapshot = await self._run_agent_once(
                user_message_text=prompt_text,
                session_id=str(uuid.uuid4()),
                case_id=case_id,
                pass_label=attempt_label,
            )
            parsed = self._parse_candidate_output(snapshot.candidate_text, case_id)
            if parsed is not None:
                return snapshot, parsed

            last_snapshot = snapshot
            if attempt < self._output_max_attempts:
                logger.warning(
                    "Analyst output was missing or invalid for case_id=%s; retrying with strict JSON instruction "
                    "(attempt %d/%d).",
                    case_id,
                    attempt + 1,
                    self._output_max_attempts,
                )
                prompt_text = _build_strict_json_retry_prompt(
                    original_prompt=user_message_text,
                    previous_output=snapshot.candidate_text,
                )

        return last_snapshot, None

    def _extract_tool_name(self, payload: Any) -> str | None:
        if payload is None:
            return None
        for candidate_key in ("name", "function_name"):
            candidate = getattr(payload, candidate_key, None)
            if candidate:
                return str(candidate)
            if isinstance(payload, dict) and payload.get(candidate_key):
                return str(payload[candidate_key])
        if hasattr(payload, "model_dump"):
            dumped = payload.model_dump()
            for candidate_key in ("name", "function_name"):
                candidate = dumped.get(candidate_key)
                if candidate:
                    return str(candidate)
        return None

    def _serialize_part_payload(self, payload: Any) -> str:
        if payload is None:
            return ""
        if hasattr(payload, "model_dump_json"):
            return payload.model_dump_json(indent=2)
        if hasattr(payload, "model_dump"):
            return json.dumps(payload.model_dump(), ensure_ascii=False, indent=2, default=str)
        if isinstance(payload, dict):
            return json.dumps(payload, ensure_ascii=False, indent=2, default=str)
        if hasattr(payload, "__dict__"):
            return json.dumps(vars(payload), ensure_ascii=False, indent=2, default=str)
        return str(payload)

    def _build_candidate_patterns(
        self,
        *,
        item_input: dict[str, Any],
        first_pass_output: dict[str, Any],
    ) -> list[str]:
        candidates: list[str] = []
        seen: set[str] = set()

        def _append(pattern: str | None) -> None:
            normalized = normalize_pattern(pattern)
            if normalized is None or normalized not in PATTERN_LABELS or normalized in seen:
                return
            seen.add(normalized)
            candidates.append(normalized)

        predicted_pattern = normalize_pattern(first_pass_output.get("pattern_type"))
        trigger_pattern = _pattern_from_trigger_label(item_input.get("trigger_label"))

        _append(predicted_pattern)
        _append(trigger_pattern)

        for base_pattern in filter(None, (predicted_pattern, trigger_pattern)):
            for related_pattern in _RELATED_PATTERN_CANDIDATES.get(base_pattern, ()):
                _append(related_pattern)

        if not first_pass_output.get("is_laundering", False):
            _append("NONE")

        _append("RANDOM")
        _append("NONE")

        return candidates[:5]

    async def __call__(self, *, item: ExperimentItem, **kwargs: Any) -> dict[str, Any]:
        item_input = item.get("input") if isinstance(item, dict) else item.input
        metadata = item.get("metadata", {}) if isinstance(item, dict) else getattr(item, "metadata", {})
        case_id = (
            item_input.get("case_id")
            if isinstance(item_input, dict) and item_input.get("case_id") is not None
            else (metadata.get("id") if isinstance(metadata, dict) else "unknown")
        )
        trigger_label = item_input.get("trigger_label", "unknown") if isinstance(item_input, dict) else "unknown"
        seed_transaction_id = (
            item_input.get("seed_transaction_id", "unknown") if isinstance(item_input, dict) else "unknown"
        )
        if self._run_label:
            logger.info(
                "Investigator agent running for %s case_id=%s trigger_label=%s seed_transaction_id=%s",
                self._run_label,
                case_id,
                trigger_label,
                seed_transaction_id,
            )
        else:
            logger.info(
                "Investigator agent running for case_id=%s trigger_label=%s seed_transaction_id=%s",
                case_id,
                trigger_label,
                seed_transaction_id,
            )
        if not isinstance(item_input, dict):
            snapshot, parsed = await self._run_agent_until_parsed(
                user_message_text=json.dumps(item_input, ensure_ascii=False, indent=2),
                case_id=case_id,
                pass_label="pass-1",
            )
            if parsed is not None:
                return _attach_routing_debug(parsed, routing_debug={"skill_routing_enabled": False, "pass_count": 1})
            if not snapshot.candidate_text:
                logger.warning("No analyst output produced for case_id=%s; using fallback output.", case_id)
                return _attach_routing_debug(
                    _fallback_output("missing final textual response"),
                    routing_debug={"skill_routing_enabled": False, "pass_count": 1},
                )
            return _attach_routing_debug(
                _fallback_output("invalid json output after first pass"),
                routing_debug={"skill_routing_enabled": False, "pass_count": 1},
            )

        routing_debug: dict[str, Any] = {
            "skill_routing_enabled": False,
            "all_skills_injected_in_base_prompt": False,
            "pass_count": 1,
            "reroute_triggered": False,
        }
        first_prompt = json.dumps(item_input, ensure_ascii=False, indent=2)

        first_snapshot, first_parsed = await self._run_agent_until_parsed(
            user_message_text=first_prompt,
            case_id=case_id,
            pass_label="pass-1",
        )
        if first_parsed is not None:
            routing_debug["first_pass_is_laundering"] = first_parsed.get("is_laundering")
            routing_debug["first_pass_pattern_type"] = first_parsed.get("pattern_type")
            candidate_patterns = self._build_candidate_patterns(item_input=item_input, first_pass_output=first_parsed)
            routing_debug["candidate_patterns"] = candidate_patterns
            if self._enable_skill_validation and candidate_patterns:
                adk_skills = load_candidate_skills(
                    candidate_patterns,
                    skill_root=self._skill_root,
                )
                routing_debug["selected_skill_names"] = [skill.name for skill in adk_skills]
                if adk_skills:
                    try:
                        validation_result = await self._skill_validator(
                            evidence_bundle=InvestigationEvidenceBundle(
                                case_input=item_input,
                                first_pass_output=first_parsed,
                                candidate_patterns=candidate_patterns,
                            ),
                            skills=adk_skills,
                            timeout_sec=self._validation_timeout_sec,
                        )
                        final_parsed = validation_result.model_dump(mode="json")
                        routing_debug.update(
                            {
                                "skill_routing_enabled": True,
                                "pass_count": 2,
                                "skill_validation_mode": "per_candidate_then_comparison",
                                "routed_primary_skill": final_parsed.get("pattern_type"),
                                "skill_validation_applied": True,
                                "final_is_laundering": final_parsed.get("is_laundering"),
                                "final_pattern_type": final_parsed.get("pattern_type"),
                            }
                        )
                        return _attach_routing_debug(final_parsed, routing_debug=routing_debug)
                    except Exception as exc:
                        logger.warning("Skill validation failed for case_id=%s; using first-pass output. Error: %s", case_id, exc)
                        routing_debug["skill_validation_error"] = str(exc)

        final_candidate_text = first_snapshot.candidate_text
        final_parsed = first_parsed

        if final_parsed is not None:
            routing_debug["final_is_laundering"] = final_parsed.get("is_laundering")
            routing_debug["final_pattern_type"] = final_parsed.get("pattern_type")
            return _attach_routing_debug(final_parsed, routing_debug=routing_debug)
        if not final_candidate_text:
            logger.warning("No analyst output produced for case_id=%s; using fallback output.", case_id)
            return _attach_routing_debug(_fallback_output("missing final textual response"), routing_debug=routing_debug)
        logger.warning("Invalid analyst output JSON; using fallback output for case_id=%s.", case_id)
        if self._debug_logs:
            logger.warning("[task-debug] case_id=%s candidate_text_snippet=%s", case_id, _truncate_text(final_candidate_text))
        return _attach_routing_debug(
            _fallback_output("invalid json output after bounded investigation passes"),
            routing_debug=routing_debug,
        )

    async def close(self) -> None:
        await self._runner.close()
        await close_adk_model_clients(self._agent)
        DbManager().aml_db().close()


def _pattern_from_trigger_label(raw_trigger_label: Any) -> str | None:
    if raw_trigger_label is None:
        return None
    token = str(raw_trigger_label).strip().upper().replace("_", "-")
    if token in PATTERN_LABELS:
        return token
    for label in PATTERN_LABELS:
        if label in token:
            return label
    return None


def _build_strict_json_retry_prompt(*, original_prompt: str, previous_output: str) -> str:
    previous_output_note = _truncate_text(previous_output, max_len=800) if previous_output else "(empty response)"
    return (
        f"{original_prompt.strip()}\n\n"
        "The previous answer was missing or was not valid JSON for the required analyst schema.\n"
        "Retry the investigation result now. Return exactly one JSON object and no markdown, no prose, no code fences.\n"
        "The JSON object must match this schema:\n"
        f"{json.dumps(_ANALYST_OUTPUT_SCHEMA, ensure_ascii=False, indent=2)}\n\n"
        "Previous invalid answer:\n"
        f"{previous_output_note}"
    )


def _read_int_env(name: str, *, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return max(1, int(raw))
    except ValueError:
        logger.warning("Invalid %s=%r; using %d.", name, raw, default)
        return default
