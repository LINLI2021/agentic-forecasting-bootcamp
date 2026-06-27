"""Evaluator metrics aggregation and report rendering."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import CritiqueMemo, TrialCaseOutcome

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _sanitize_filename(value: str) -> str:
    """Convert arbitrary values into filename-safe strings."""
    sanitized = "".join(char if char.isalnum() or char in "._-" else "_" for char in value.strip())
    return sanitized.strip("._-") or "value"


def _format_metric_value(value: Any) -> str:
    """Format metric value for markdown rendering."""
    if isinstance(value, float):
        return f"{value:.4f}"
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _render_markdown_table(metrics: dict[str, Any]) -> str:
    """Render metric dictionary as a Markdown table."""
    lines = ["| Metric | Value |", "| --- | --- |"]
    for metric_name, metric_value in metrics.items():
        safe_name = str(metric_name).replace("|", "\\|")
        safe_value = _format_metric_value(metric_value).replace("|", "\\|")
        lines.append(f"| {safe_name} | {safe_value} |")
    return "\n".join(lines)


def _compute_reliability_summary(
    *,
    outcomes: list[TrialCaseOutcome],
    reliability_threshold: float,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Compute per-case and overall reliability metrics."""
    per_case_counts: dict[str, dict[str, int]] = {}
    for outcome in outcomes:
        bucket = per_case_counts.setdefault(outcome.case_id, {"passes": 0, "total": 0})
        bucket["total"] += 1
        if outcome.trial_pass:
            bucket["passes"] += 1

    per_case_summary: dict[str, dict[str, Any]] = {}
    for case_id, stats in per_case_counts.items():
        total = stats["total"]
        passes = stats["passes"]
        consistency_rate = float(passes) / float(total) if total else 0.0
        per_case_summary[case_id] = {
            "passes": passes,
            "total_trials": total,
            "case_consistency_rate": consistency_rate,
            "meets_threshold": consistency_rate >= reliability_threshold,
        }

    case_rates = [value["case_consistency_rate"] for value in per_case_summary.values()]
    overall_reliability_rate = sum(case_rates) / len(case_rates) if case_rates else 0.0
    reliable_case_count = sum(1 for value in per_case_summary.values() if value["meets_threshold"])
    is_laundering_comparable_outcomes = [
        outcome
        for outcome in outcomes
        if outcome.expected_is_laundering is not None and outcome.predicted_is_laundering is not None
    ]
    pattern_comparable_outcomes = [
        outcome
        for outcome in outcomes
        if outcome.pattern_type_expected != "UNKNOWN" and outcome.pattern_type_predicted != "UNKNOWN"
    ]
    is_laundering_correct_count = sum(
        1
        for outcome in is_laundering_comparable_outcomes
        if outcome.expected_is_laundering == outcome.predicted_is_laundering
    )
    pattern_match_count = sum(
        1
        for outcome in pattern_comparable_outcomes
        if outcome.pattern_type_expected == outcome.pattern_type_predicted
    )

    overall_summary: dict[str, Any] = {
        "case_count": len(per_case_summary),
        "overall_reliability_rate": overall_reliability_rate,
        "reliable_case_count": reliable_case_count,
        "reliability_threshold": reliability_threshold,
        "is_laundering_correct_rate": (
            float(is_laundering_correct_count) / float(len(is_laundering_comparable_outcomes))
            if is_laundering_comparable_outcomes
            else 0.0
        ),
        "pattern_match_rate": (
            float(pattern_match_count) / float(len(pattern_comparable_outcomes))
            if pattern_comparable_outcomes
            else 0.0
        ),
    }
    return per_case_summary, overall_summary


def _compute_memo_metrics(memos: list[CritiqueMemo]) -> dict[str, Any]:
    """Aggregate memo metrics for reporting."""
    failure_counts = Counter(memo.failure_type for memo in memos)
    pattern_counts = Counter(memo.pattern_type_expected for memo in memos)
    return {
        "memo_count_total": len(memos),
        "memo_count_by_failure_type": dict(failure_counts),
        "memo_count_by_pattern_type": dict(pattern_counts),
    }


def _render_per_case_table(per_case_summary: dict[str, dict[str, Any]]) -> str:
    """Render per-case reliability details as markdown table."""
    lines = [
        "| Case ID | Passes | Total Trials | Consistency Rate | Meets Threshold |",
        "| --- | --- | --- | --- | --- |",
    ]
    for case_id in sorted(per_case_summary.keys()):
        summary = per_case_summary[case_id]
        lines.append(
            "| {case_id} | {passes} | {total_trials} | {rate:.4f} | {meets} |".format(
                case_id=str(case_id).replace("|", "\\|"),
                passes=summary["passes"],
                total_trials=summary["total_trials"],
                rate=summary["case_consistency_rate"],
                meets="Yes" if summary["meets_threshold"] else "No",
            )
        )
    return "\n".join(lines)


def write_markdown_report(
    *,
    dataset_name: str,
    dataset_path: str,
    num_trials: int,
    investigator_prompt_profile: str,
    reliability_summary: dict[str, Any],
    per_case_summary: dict[str, dict[str, Any]],
    memo_metrics: dict[str, Any],
    trial_results: list[Any],
    outcomes: list[TrialCaseOutcome],
) -> Path:
    """Persist evaluation + reliability + memo metrics to markdown report."""
    report_dir = PROJECT_ROOT / "report"
    report_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now()
    generated_at = now.strftime("%Y-%m-%d %H:%M:%S")
    file_timestamp = now.strftime("%Y%m%d_%H%M%S")
    report_path = report_dir / f"{_sanitize_filename(dataset_name)}_eval_{file_timestamp}.md"

    lines: list[str] = [
        "# AML Evaluator Report",
        "",
        f"- Generated at: {generated_at}",
        f"- Dataset name: `{dataset_name}`",
        f"- Dataset path: `{dataset_path}`",
        f"- Trial count: `{num_trials}`",
        f"- Investigator base prompt profile: `{investigator_prompt_profile}`",
        "",
        "## Reliability Summary",
        "",
        _render_markdown_table(reliability_summary),
        "",
        "## Per-Case Consistency",
        "",
    ]

    if per_case_summary:
        lines.extend([_render_per_case_table(per_case_summary), ""])
    else:
        lines.extend(["_No per-case reliability results available._", ""])

    lines.extend(
        [
            "## Memo Metrics",
            "",
            _render_markdown_table({"memo_count_total": memo_metrics.get("memo_count_total", 0)}),
            "",
            "### Memo Count By Failure Type",
            "",
            _render_markdown_table(memo_metrics.get("memo_count_by_failure_type", {})),
            "",
            "### Memo Count By Pattern Type",
            "",
            _render_markdown_table(memo_metrics.get("memo_count_by_pattern_type", {})),
            "",
            "## Trial Snapshots",
            "",
        ]
    )

    for trial_index, trial_result in enumerate(trial_results, start=1):
        lines.append(f"### Trial {trial_index}")
        lines.append("")

        run_evaluations = getattr(getattr(trial_result, "experiment", None), "run_evaluations", [])
        run_metrics = {evaluation.name: evaluation.value for evaluation in run_evaluations} if run_evaluations else {}
        if run_metrics:
            lines.append("#### Run-Level Metrics")
            lines.append("")
            lines.append(_render_markdown_table(run_metrics))
            lines.append("")

        trace_evaluations = getattr(trial_result, "trace_evaluations", None)
        if trace_evaluations:
            trace_summary = {
                "Successful Traces": len(getattr(trace_evaluations, "evaluations_by_trace_id", {})),
                "Skipped Traces": len(getattr(trace_evaluations, "skipped_trace_ids", [])),
                "Failed Traces": len(getattr(trace_evaluations, "failed_trace_ids", [])),
            }
            lines.append("#### Trace Summary")
            lines.append("")
            lines.append(_render_markdown_table(trace_summary))
            lines.append("")

        trial_outcomes = [outcome for outcome in outcomes if outcome.trial_index == trial_index]
        failed_count = sum(1 for outcome in trial_outcomes if outcome.failure_type is not None)
        trial_pass_count = sum(1 for outcome in trial_outcomes if outcome.trial_pass)
        lines.append("#### Case Outcome Snapshot")
        lines.append("")
        lines.append(
            _render_markdown_table(
                {
                    "Cases in Trial": len(trial_outcomes),
                    "Trial Pass Count": trial_pass_count,
                    "Trial Fail Count": failed_count,
                }
            )
        )
        lines.append("")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
