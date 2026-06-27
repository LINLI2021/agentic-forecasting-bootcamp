"""Report writing helpers for skill consolidation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .models import PatternConsolidationResult


def write_consolidation_report(
    *,
    report_dir: Path,
    memo_dir: Path,
    skill_dir: Path,
    results: list[PatternConsolidationResult],
) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    report_path = report_dir / f"skill_consolidation_{now.strftime('%Y%m%d_%H%M%S')}.md"

    lines: list[str] = [
        "# Skill Consolidation Report",
        "",
        f"- Generated at: {now.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Memo dir: `{memo_dir}`",
        f"- Skill dir: `{skill_dir}`",
    ]

    lines.extend(["", "## Files", ""])
    if results:
        lines.extend(
            [
                "| Pattern | Status | Operation | Memo Count | File | Error |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for result in results:
            lines.append(
                "| {pattern} | {status} | {operation} | {memo_count} | {path} | {error} |".format(
                    pattern=result.pattern_type.replace("|", "\\|"),
                    status=result.status,
                    operation=result.operation,
                    memo_count=result.memo_count,
                    path=str(result.skill_path).replace("|", "\\|"),
                    error=(result.error or "").replace("|", "\\|"),
                )
            )
    else:
        lines.append("_No pattern skills were generated._")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path
