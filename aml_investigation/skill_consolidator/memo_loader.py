"""Memo parsing and loading helpers for skill consolidation."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

import click

from evaluator.models import CritiqueMemoRecord
from .utils import normalize_pattern, safe_read_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
logger = logging.getLogger(__name__)


def _parse_trial_index(value: Any) -> int:
    try:
        parsed = int(value)
        return parsed if parsed >= 1 else 1
    except Exception:
        return 1


def _extract_markdown_section(content: str, heading: str) -> str:
    pattern = rf"^##\s+{re.escape(heading)}\s*$\n(.*?)(?=^\s*##\s+|\Z)"
    match = re.search(pattern, content, flags=re.MULTILINE | re.DOTALL)
    if not match:
        return ""
    return match.group(1).strip()


def _parse_memo_markdown(path: Path) -> CritiqueMemoRecord | None:
    try:
        content = safe_read_text(path)
    except Exception as exc:
        logger.warning("Failed to read memo file %s: %s", path, exc)
        return None

    metadata: dict[str, str] = {}
    for line in content.splitlines():
        if not line.startswith("- "):
            continue
        match = re.match(r"^- ([a-zA-Z0-9_]+):\s*(.+)$", line.strip())
        if not match:
            continue
        key = match.group(1).strip()
        raw_value = match.group(2).strip()
        if raw_value.startswith("`") and raw_value.endswith("`"):
            raw_value = raw_value[1:-1]
        metadata[key] = raw_value

    if not metadata and "## Evidence Summary" not in content:
        return None

    pattern_expected = normalize_pattern(metadata.get("pattern_type_expected") or path.parent.name or "UNKNOWN")

    return CritiqueMemoRecord(
        memo_id=metadata.get("memo_id", path.stem),
        created_at=metadata.get("created_at", ""),
        dataset_name=metadata.get("dataset_name", ""),
        case_id=metadata.get("case_id", "UNKNOWN_CASE"),
        trial_index=_parse_trial_index(metadata.get("trial_index", 1)),
        pattern_type_expected=pattern_expected,
        pattern_type_predicted=normalize_pattern(metadata.get("pattern_type_predicted", "UNKNOWN")),
        failure_type=metadata.get("failure_type", "PatternMismatch"),
        evidence_summary=_extract_markdown_section(content, "Evidence Summary"),
        root_cause_hypothesis=_extract_markdown_section(content, "Root Cause Hypothesis"),
        recommended_fix_actions=_extract_markdown_section(content, "Recommended Fix Actions"),
        candidate_skill_patch=_extract_markdown_section(content, "Candidate Skill Patch"),
        source_path=path.resolve(),
    )


def _from_index_record(record: dict[str, Any]) -> CritiqueMemoRecord | None:
    memo_path_value = record.get("memo_path")
    source_path: Path | None = None
    if isinstance(memo_path_value, str) and memo_path_value.strip():
        raw_path = Path(memo_path_value.strip())
        source_path = raw_path if raw_path.is_absolute() else (PROJECT_ROOT / raw_path).resolve()

    parsed_from_md: CritiqueMemoRecord | None = None
    if source_path and source_path.exists():
        parsed_from_md = _parse_memo_markdown(source_path)

    def pick_str(key: str, fallback: str = "") -> str:
        value = record.get(key)
        if value is not None and str(value).strip():
            return str(value)
        if parsed_from_md is not None:
            return str(getattr(parsed_from_md, key, fallback) or fallback)
        return fallback

    memo_id = pick_str("memo_id", "UNKNOWN_MEMO")
    if memo_id == "UNKNOWN_MEMO" and parsed_from_md is not None:
        memo_id = parsed_from_md.memo_id

    trial_index_raw = record.get("trial_index")
    trial_index = _parse_trial_index(
        trial_index_raw if trial_index_raw is not None else (parsed_from_md.trial_index if parsed_from_md else 1)
    )

    pattern_expected = normalize_pattern(pick_str("pattern_type_expected", "UNKNOWN"))
    pattern_predicted = normalize_pattern(pick_str("pattern_type_predicted", "UNKNOWN"))

    return CritiqueMemoRecord(
        memo_id=memo_id,
        created_at=pick_str("created_at"),
        dataset_name=pick_str("dataset_name"),
        case_id=pick_str("case_id", "UNKNOWN_CASE"),
        trial_index=trial_index,
        pattern_type_expected=pattern_expected,
        pattern_type_predicted=pattern_predicted,
        failure_type=pick_str("failure_type", "PatternMismatch"),
        evidence_summary=pick_str("evidence_summary"),
        root_cause_hypothesis=pick_str("root_cause_hypothesis"),
        recommended_fix_actions=pick_str("recommended_fix_actions"),
        candidate_skill_patch=pick_str("candidate_skill_patch"),
        source_path=source_path,
    )


def _load_selected_memo_ids(path: Path | None) -> set[str]:
    if path is None:
        return set()
    if not path.exists():
        raise click.ClickException(f"selected memo id file not found: {path}")
    memo_ids: set[str] = set()
    for raw_line in safe_read_text(path).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        memo_ids.add(line)
    return memo_ids


def _load_memos_from_index(index_path: Path) -> list[CritiqueMemoRecord]:
    if not index_path.exists():
        return []
    memos: list[CritiqueMemoRecord] = []
    for line_number, raw_line in enumerate(safe_read_text(index_path).splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except Exception as exc:
            logger.warning("Skipping invalid JSON in %s:%d (%s)", index_path, line_number, exc)
            continue
        if not isinstance(payload, dict):
            continue
        memo = _from_index_record(payload)
        if memo is not None:
            memos.append(memo)
    return memos


def _load_memos_from_directory(memo_dir: Path) -> list[CritiqueMemoRecord]:
    if not memo_dir.exists():
        return []
    memos: list[CritiqueMemoRecord] = []
    for memo_path in sorted(memo_dir.rglob("*.md")):
        parsed = _parse_memo_markdown(memo_path)
        if parsed is not None:
            memos.append(parsed)
    return memos


def load_memos(
    *,
    memo_dir: Path,
    memo_index_path: Path,
    selected_memo_ids_file: Path | None,
    patterns: tuple[str, ...],
) -> list[CritiqueMemoRecord]:
    """Load critique memos from index and raw markdown files."""
    selected_ids = _load_selected_memo_ids(selected_memo_ids_file)
    pattern_filters = {normalize_pattern(pattern) for pattern in patterns if str(pattern).strip()}

    collected: list[CritiqueMemoRecord] = []
    seen: set[str] = set()

    for memo in _load_memos_from_index(memo_index_path):
        key = memo.memo_id or (str(memo.source_path) if memo.source_path else memo.case_id)
        if key in seen:
            continue
        seen.add(key)
        collected.append(memo)

    for memo in _load_memos_from_directory(memo_dir):
        path_key = f"path::{memo.source_path}" if memo.source_path else memo.memo_id
        memo_key = memo.memo_id or path_key
        if memo_key in seen or path_key in seen:
            continue
        seen.add(memo_key)
        seen.add(path_key)
        collected.append(memo)

    if selected_ids:
        collected = [memo for memo in collected if memo.memo_id in selected_ids]
    if pattern_filters:
        collected = [memo for memo in collected if normalize_pattern(memo.pattern_type_expected) in pattern_filters]

    collected.sort(key=lambda memo: (memo.pattern_type_expected, memo.created_at, memo.memo_id))
    return collected
