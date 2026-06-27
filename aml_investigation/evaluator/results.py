"""Trial outcome extraction and critique memo generation helpers."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from aieng.agent_evals.aml_investigation.graders._common import normalize_pattern
from aieng.agent_evals.async_client_manager import AsyncClientManager

from .critique_memo_agent import generate_critique_memo_with_agent
from .models import CritiqueFailureType, CritiqueMemo, TrialCaseOutcome

PROJECT_ROOT = Path(__file__).resolve().parents[1]

logger = logging.getLogger(__name__)
_CRITIQUE_FAILURE_TYPES = {"FP", "FN", "PatternMismatch", "ExecutionError"}


def build_critique_memo_output_prompt(
    *,
    dataset_name: str,
    case_id: str,
    trial_index: int,
    pattern_type_expected: str,
    pattern_type_predicted: str,
    failure_type: CritiqueFailureType,
    failure_context: str,
) -> str:
    """Build strict output instructions so LLM emits valid CritiqueMemo JSON."""
    schema_template = {
        "memo_id": "string",
        "created_at": "YYYY-MM-DDTHH:MM:SS",
        "dataset_name": dataset_name,
        "case_id": case_id,
        "trial_index": trial_index,
        "pattern_type_expected": pattern_type_expected,
        "pattern_type_predicted": pattern_type_predicted,
        "failure_type": failure_type,
        "evidence_summary": "string",
        "root_cause_hypothesis": "string",
        "recommended_fix_actions": "string",
        "candidate_skill_patch": "string",
    }
    prompt_text = (
        "You are an AML evaluator assistant.\n"
        "Before writing the memo, mirror investigator reasoning using the provided context:\n"
        "1) validate laundering vs benign determination,\n"
        "2) validate typology assignment "
        "(FAN-IN/FAN-OUT/GATHER-SCATTER/SCATTER-GATHER/STACK/CYCLE/BIPARTITE/RANDOM/NONE),\n"
        "3) validate trace/process quality and policy/runtime issues,\n"
        "4) map failure to FP/FN/PatternMismatch/ExecutionError.\n"
        "Do not load or rely on pattern-specific SKILL.md text for the expected or predicted label in this memo step.\n"
        "Assume any AML typology guidance was already handled by the investigator base prompt selected for the run.\n"
        "Then produce one critique memo.\n"
        "Return ONLY a single valid JSON object. No markdown, no code fences, no extra keys.\n"
        f"Allowed failure_type values: {sorted(_CRITIQUE_FAILURE_TYPES)}.\n"
        f"Schema:\n{json.dumps(schema_template, indent=2)}\n\n"
    )
    prompt_text += f"Failure context:\n{failure_context}"
    return prompt_text


def parse_critique_memo_from_llm_output(llm_output: str) -> CritiqueMemo:
    """Parse and validate LLM output into a CritiqueMemo dataclass."""
    cleaned_output = llm_output.strip()
    if cleaned_output.startswith("```"):
        cleaned_output = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned_output)
        cleaned_output = re.sub(r"\s*```$", "", cleaned_output)

    payload = json.loads(cleaned_output)
    if not isinstance(payload, dict):
        raise ValueError("LLM output must be a JSON object.")
    return CritiqueMemo.from_dict(payload)


def _sanitize_filename(value: str) -> str:
    """Convert arbitrary values into filename-safe strings."""
    sanitized = re.sub(r"[^a-zA-Z0-9._-]+", "_", value.strip())
    return sanitized.strip("._-") or "value"


def _coerce_bool(value: Any) -> bool | None:
    """Best-effort boolean coercion."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
    return None


def _normalize_pattern_label(value: Any) -> str:
    """Normalize raw pattern labels, including enum-like string reprs."""
    if value is None:
        return "UNKNOWN"
    token = str(value).strip()
    match = re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.(?P<name>[A-Za-z0-9_]+)", token)
    if match:
        token = match.group("name").replace("_", "-")
    normalized = normalize_pattern(token)
    return normalized if normalized is not None else "UNKNOWN"


def _metric_is_pass(value: Any) -> bool:
    """Interpret evaluator metric values as pass/fail."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return float(value) >= 0.999
    return False


def _to_plain_dict(value: Any) -> dict[str, Any]:
    """Convert model-like objects into plain dicts."""
    if isinstance(value, dict):
        return value
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        try:
            dumped = value.model_dump()
            if isinstance(dumped, dict):
                return dumped
        except Exception:
            return {}
    if hasattr(value, "__dict__"):
        try:
            return {key: item for key, item in vars(value).items() if not key.startswith("_")}
        except Exception:
            return {}
    return {}


def _extract_case_id(item_result: Any, index: int) -> str:
    """Extract case identifier from metadata/input with robust fallbacks."""
    fallback = f"Item {index}"
    item = getattr(item_result, "item", None)
    item_dict = _to_plain_dict(item)

    metadata = item_dict.get("metadata")
    if isinstance(metadata, dict):
        meta_id = metadata.get("id")
        if meta_id is not None:
            return str(meta_id)

    input_payload = item_dict.get("input")
    if isinstance(input_payload, dict):
        case_id = input_payload.get("case_id")
        if case_id is not None:
            return str(case_id)

    return fallback


def _extract_expected_output(item_result: Any) -> dict[str, Any]:
    """Extract expected output payload from item_result."""
    item = getattr(item_result, "item", None)
    item_dict = _to_plain_dict(item)
    expected_output = item_dict.get("expected_output")
    return expected_output if isinstance(expected_output, dict) else {}


def _extract_trace_error(results: Any, item_result: Any) -> str | None:
    """Extract trace error snippet when trace evaluation failed/skipped."""
    trace_evals = getattr(results, "trace_evaluations", None)
    if not trace_evals:
        return None
    trace_id = getattr(item_result, "trace_id", None)
    if not trace_id:
        return None
    errors = getattr(trace_evals, "errors_by_trace_id", {})
    if isinstance(errors, dict) and trace_id in errors:
        value = errors.get(trace_id)
        return str(value) if value else None
    return None


def log_failed_trace_urls(results: Any) -> None:
    """Log one concise line per failed trace with direct Langfuse URL."""
    trace_evals = getattr(results, "trace_evaluations", None)
    if not trace_evals:
        return

    failed_trace_ids = getattr(trace_evals, "failed_trace_ids", [])
    if not failed_trace_ids:
        return

    try:
        langfuse_client = AsyncClientManager.get_instance().langfuse_client
    except Exception as exc:
        logger.warning("Could not access Langfuse client for failed trace URLs: %s", exc)
        return

    for trace_id in failed_trace_ids:
        trace_id_str = str(trace_id)
        trace_url: str | None = None
        try:
            trace_url = langfuse_client.get_trace_url(trace_id=trace_id_str)
        except Exception:
            trace_url = None
        logger.warning("Failed trace %s URL: %s", trace_id_str, trace_url or "(unavailable)")


def _to_jsonable(value: Any, *, depth: int = 0, max_depth: int = 10) -> Any:
    """Best-effort conversion of arbitrary objects into JSON-safe values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if depth >= max_depth:
        return str(value)
    if isinstance(value, dict):
        return {str(key): _to_jsonable(item, depth=depth + 1, max_depth=max_depth) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_jsonable(item, depth=depth + 1, max_depth=max_depth) for item in value]
    if hasattr(value, "model_dump"):
        try:
            return _to_jsonable(value.model_dump(), depth=depth + 1, max_depth=max_depth)
        except Exception:
            return str(value)
    if hasattr(value, "__dict__"):
        try:
            plain = {key: item for key, item in vars(value).items() if not key.startswith("_")}
            return _to_jsonable(plain, depth=depth + 1, max_depth=max_depth)
        except Exception:
            return str(value)
    return str(value)


def _extract_trace_eval_metrics(results: Any, trace_id: str | None) -> list[dict[str, Any]]:
    """Extract trace-level evaluator outputs for one trace ID."""
    if not trace_id:
        return []

    trace_evals = getattr(results, "trace_evaluations", None)
    if not trace_evals:
        return []

    evaluations_by_trace_id = getattr(trace_evals, "evaluations_by_trace_id", {})
    if not isinstance(evaluations_by_trace_id, dict):
        return []

    evaluations = evaluations_by_trace_id.get(trace_id)
    if not isinstance(evaluations, list):
        return []

    metrics: list[dict[str, Any]] = []
    for evaluation in evaluations:
        metrics.append(
            {
                "name": getattr(evaluation, "name", None),
                "value": getattr(evaluation, "value", None),
                "comment": getattr(evaluation, "comment", None),
                "metadata": _to_jsonable(getattr(evaluation, "metadata", None)),
            }
        )
    return metrics


def _fetch_full_trace_context(*, trace_id: str | None, trace_wait_max_sec: int) -> dict[str, Any] | None:
    """Fetch and serialize full Langfuse trace payload for memo root-cause analysis."""
    if not trace_id:
        return None

    try:
        langfuse_client = AsyncClientManager.get_instance().langfuse_client
        deadline = time.monotonic() + max(1, trace_wait_max_sec)
        last_trace: Any | None = None
        last_error: str | None = None
        sleep_sec = 1.0

        while time.monotonic() < deadline:
            try:
                trace = langfuse_client.api.trace.get(trace_id)
                last_trace = trace
                is_ready = getattr(trace, "input", None) is not None and getattr(trace, "output", None) is not None
                if is_ready:
                    trace_payload = _to_jsonable(trace)
                    observation_count = None
                    if isinstance(trace_payload, dict):
                        observations = trace_payload.get("observations")
                        if isinstance(observations, list):
                            observation_count = len(observations)
                    return {
                        "trace_id": trace_id,
                        "trace_fetch_status": "ready",
                        "trace_ready": True,
                        "observation_count": observation_count,
                        "trace": trace_payload,
                    }
            except Exception as exc:
                last_error = str(exc)

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(sleep_sec, remaining))
            sleep_sec = min(sleep_sec * 1.5, 5.0)

        if last_trace is None:
            if last_error:
                return {
                    "trace_id": trace_id,
                    "trace_fetch_status": "fetch_error",
                    "trace_ready": False,
                    "trace_fetch_error": last_error,
                    "trace": None,
                }
            return {
                "trace_id": trace_id,
                "trace_fetch_status": "not_found",
                "trace_ready": False,
                "trace": None,
            }

        trace_payload = _to_jsonable(last_trace)
        observation_count = None
        if isinstance(trace_payload, dict):
            observations = trace_payload.get("observations")
            if isinstance(observations, list):
                observation_count = len(observations)
        return {
            "trace_id": trace_id,
            "trace_fetch_status": "partial_not_ready",
            "trace_ready": False,
            "observation_count": observation_count,
            "trace": trace_payload,
        }
    except Exception as exc:
        logger.warning("Failed to fetch full trace context for trace_id=%s: %s", trace_id, exc)
        return {
            "trace_id": trace_id,
            "trace_fetch_status": "fetch_error",
            "trace_ready": False,
            "trace_fetch_error": str(exc),
            "trace": None,
        }


def _infer_failure_type(
    *,
    expected_is_laundering: bool | None,
    predicted_is_laundering: bool | None,
    pattern_mismatch: bool,
    execution_error: bool,
) -> CritiqueFailureType:
    """Infer failure category with deterministic precedence."""
    if execution_error:
        return "ExecutionError"
    if expected_is_laundering is True and predicted_is_laundering is False:
        return "FN"
    if expected_is_laundering is False and predicted_is_laundering is True:
        return "FP"
    if pattern_mismatch:
        return "PatternMismatch"
    return "PatternMismatch"


def _build_failure_context(
    *,
    case_id: str,
    trial_index: int,
    item_input: dict[str, Any],
    expected_output: dict[str, Any],
    predicted_output: dict[str, Any],
    item_metrics: dict[str, Any],
    trace_id: str | None,
    trace_eval_metrics: list[dict[str, Any]],
    trace_error: str | None,
    full_trace_context: dict[str, Any] | None,
    execution_error: str | None,
) -> str:
    """Build compact JSON context for evaluator-LLM critique generation."""
    payload = {
        "case_id": case_id,
        "trial_index": trial_index,
        "input": item_input,
        "expected_output": expected_output,
        "predicted_output": predicted_output,
        "item_metrics": item_metrics,
        "trace_id": trace_id,
        "trace_eval_metrics": trace_eval_metrics,
        "trace_error": trace_error,
        "full_trace_context": full_trace_context,
        "execution_error": execution_error,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def _save_memo_markdown(*, memo: CritiqueMemo, memo_root: Path) -> Path:
    """Save one critique memo as markdown and return its path."""
    day_folder = datetime.now().strftime("%Y%m%d")
    pattern_folder = _sanitize_filename(memo.pattern_type_expected or "UNKNOWN")
    case_token = _sanitize_filename(memo.case_id)
    filename = f"case_{case_token}_trial_{memo.trial_index}_{_sanitize_filename(memo.memo_id)}.md"

    target_dir = memo_root / day_folder / pattern_folder
    target_dir.mkdir(parents=True, exist_ok=True)
    memo_path = target_dir / filename

    lines = [
        "# Critique Memo",
        "",
        f"- memo_id: `{memo.memo_id}`",
        f"- created_at: `{memo.created_at}`",
        f"- dataset_name: `{memo.dataset_name}`",
        f"- case_id: `{memo.case_id}`",
        f"- trial_index: `{memo.trial_index}`",
        f"- pattern_type_expected: `{memo.pattern_type_expected}`",
        f"- pattern_type_predicted: `{memo.pattern_type_predicted}`",
        f"- failure_type: `{memo.failure_type.value if hasattr(memo.failure_type, 'value') else memo.failure_type}`",
        "",
        "## Evidence Summary",
        memo.evidence_summary,
        "",
        "## Root Cause Hypothesis",
        memo.root_cause_hypothesis,
        "",
        "## Recommended Fix Actions",
        memo.recommended_fix_actions,
        "",
        "## Candidate Skill Patch",
        memo.candidate_skill_patch,
        "",
    ]
    memo_path.write_text("\n".join(lines), encoding="utf-8")
    return memo_path


def _append_memo_index(*, memo: CritiqueMemo, memo_path: Path) -> None:
    """Append one memo record to memos/index.jsonl."""
    index_path = PROJECT_ROOT / "memos" / "index.jsonl"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    record = memo.to_dict()
    record["memo_path"] = str(memo_path)
    with index_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def _create_fallback_memo(
    *,
    dataset_name: str,
    case_id: str,
    trial_index: int,
    pattern_type_expected: str,
    pattern_type_predicted: str,
    failure_type: CritiqueFailureType,
    error_detail: str,
) -> CritiqueMemo:
    """Create fallback memo if evaluator-LLM generation fails."""
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    memo_id = f"memo_{uuid.uuid4().hex[:12]}"
    return CritiqueMemo(
        memo_id=memo_id,
        created_at=now,
        dataset_name=dataset_name,
        case_id=case_id,
        trial_index=trial_index,
        pattern_type_expected=pattern_type_expected,
        pattern_type_predicted=pattern_type_predicted,
        failure_type=failure_type,
        evidence_summary=(
            "Evaluator agent could not produce structured memo output."
            f" Error detail: {error_detail}"
        ),
        root_cause_hypothesis="Memo generation path failed; execution fallback was used.",
        recommended_fix_actions="Inspect evaluator-agent logs and retry memo generation for this case.",
        candidate_skill_patch="No patch generated due to evaluator-agent failure.",
    )


def _generate_critique_memo(
    *,
    dataset_name: str,
    case_id: str,
    trial_index: int,
    pattern_type_expected: str,
    pattern_type_predicted: str,
    failure_type: CritiqueFailureType,
    failure_context: str,
    llm_timeout_sec: int,
) -> CritiqueMemo:
    """Generate structured critique memo via evaluator agent with safe fallback."""
    prompt = build_critique_memo_output_prompt(
        dataset_name=dataset_name,
        case_id=case_id,
        trial_index=trial_index,
        pattern_type_expected=pattern_type_expected,
        pattern_type_predicted=pattern_type_predicted,
        failure_type=failure_type,
        failure_context=failure_context,
    )
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    generated_memo_id = f"memo_{uuid.uuid4().hex[:12]}"

    try:
        llm_output = asyncio.run(generate_critique_memo_with_agent(prompt_text=prompt, timeout_sec=llm_timeout_sec))
        parsed_memo = parse_critique_memo_from_llm_output(llm_output)
        return CritiqueMemo(
            memo_id=generated_memo_id,
            created_at=now,
            dataset_name=dataset_name,
            case_id=case_id,
            trial_index=trial_index,
            pattern_type_expected=pattern_type_expected,
            pattern_type_predicted=pattern_type_predicted,
            failure_type=failure_type,
            evidence_summary=parsed_memo.evidence_summary,
            root_cause_hypothesis=parsed_memo.root_cause_hypothesis,
            recommended_fix_actions=parsed_memo.recommended_fix_actions,
            candidate_skill_patch=parsed_memo.candidate_skill_patch,
        )
    except Exception as exc:
        logger.warning("Failed to generate structured memo for case_id=%s trial=%d: %s", case_id, trial_index, exc)
        return _create_fallback_memo(
            dataset_name=dataset_name,
            case_id=case_id,
            trial_index=trial_index,
            pattern_type_expected=pattern_type_expected,
            pattern_type_predicted=pattern_type_predicted,
            failure_type=failure_type,
            error_detail=str(exc),
        )


def collect_trial_outcomes(
    *,
    dataset_name: str,
    trial_index: int,
    results: Any,
    enable_critique_memos: bool,
    llm_timeout_sec: int,
    trace_wait_max_sec: int,
    memo_root: Path,
) -> tuple[list[TrialCaseOutcome], list[CritiqueMemo]]:
    """Collect per-case outcomes and generate memos for failed case-trials."""
    outcomes: list[TrialCaseOutcome] = []
    memos: list[CritiqueMemo] = []

    item_results = getattr(getattr(results, "experiment", None), "item_results", [])
    for index, item_result in enumerate(item_results, start=1):
        case_id = _extract_case_id(item_result, index=index)
        item_payload = _to_plain_dict(getattr(item_result, "item", None))
        item_input = item_payload.get("input") if isinstance(item_payload.get("input"), dict) else {}
        expected_output = _extract_expected_output(item_result)
        predicted_output = _to_plain_dict(getattr(item_result, "output", None))
        evaluations = getattr(item_result, "evaluations", [])
        item_metrics = {evaluation.name: evaluation.value for evaluation in evaluations}

        expected_pattern = _normalize_pattern_label(expected_output.get("pattern_type", "UNKNOWN"))
        predicted_pattern = _normalize_pattern_label(predicted_output.get("pattern_type", "UNKNOWN"))
        pattern_metric_value = item_metrics.get("pattern_type_correct")
        pattern_mismatch = (
            pattern_metric_value is not None and not _metric_is_pass(pattern_metric_value)
        ) or (
            pattern_metric_value is None
            and expected_pattern != "UNKNOWN"
            and predicted_pattern != "UNKNOWN"
            and expected_pattern != predicted_pattern
        )

        expected_is = _coerce_bool(expected_output.get("is_laundering"))
        predicted_is = _coerce_bool(predicted_output.get("is_laundering"))
        is_laundering_correct = expected_is is not None and predicted_is is not None and expected_is == predicted_is
        trial_pass = bool(is_laundering_correct and not pattern_mismatch)
        execution_error_text: str | None = None

        item_error = getattr(item_result, "error", None)
        if item_error:
            execution_error_text = str(item_error)
        if not predicted_output:
            execution_error_text = execution_error_text or "Missing/empty model output"

        trace_error = _extract_trace_error(results, item_result)
        if trace_error and not execution_error_text:
            execution_error_text = f"Trace issue: {trace_error}"

        is_failed = (not trial_pass) or pattern_mismatch or (execution_error_text is not None)
        failure_type: CritiqueFailureType | None = None
        if is_failed:
            failure_type = _infer_failure_type(
                expected_is_laundering=expected_is,
                predicted_is_laundering=predicted_is,
                pattern_mismatch=pattern_mismatch,
                execution_error=execution_error_text is not None,
            )

        outcomes.append(
            TrialCaseOutcome(
                trial_index=trial_index,
                case_id=case_id,
                trial_pass=trial_pass,
                expected_is_laundering=expected_is,
                predicted_is_laundering=predicted_is,
                pattern_type_expected=expected_pattern,
                pattern_type_predicted=predicted_pattern,
                failure_type=failure_type,
            )
        )

        if is_failed and enable_critique_memos and failure_type is not None:
            trace_id = getattr(item_result, "trace_id", None)
            trace_eval_metrics = _extract_trace_eval_metrics(results, trace_id)
            full_trace_context = _fetch_full_trace_context(trace_id=trace_id, trace_wait_max_sec=trace_wait_max_sec)
            failure_context = _build_failure_context(
                case_id=case_id,
                trial_index=trial_index,
                item_input=item_input,
                expected_output=expected_output,
                predicted_output=predicted_output,
                item_metrics=item_metrics,
                trace_id=trace_id,
                trace_eval_metrics=trace_eval_metrics,
                trace_error=trace_error,
                full_trace_context=full_trace_context,
                execution_error=execution_error_text,
            )
            memo = _generate_critique_memo(
                dataset_name=dataset_name,
                case_id=case_id,
                trial_index=trial_index,
                pattern_type_expected=expected_pattern,
                pattern_type_predicted=predicted_pattern,
                failure_type=failure_type,
                failure_context=failure_context,
                llm_timeout_sec=llm_timeout_sec,
            )
            memo_path = _save_memo_markdown(memo=memo, memo_root=memo_root)
            _append_memo_index(memo=memo, memo_path=memo_path)
            memos.append(memo)

    return outcomes, memos
