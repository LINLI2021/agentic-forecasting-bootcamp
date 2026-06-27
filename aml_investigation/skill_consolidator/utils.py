"""Shared utility helpers for skill consolidation."""

from __future__ import annotations

import re
from pathlib import Path


def sanitize_token(value: str) -> str:
    sanitized = re.sub(r"[^a-zA-Z0-9._-]+", "_", (value or "").strip())
    return sanitized.strip("._-") or "UNKNOWN"


def normalize_pattern(value: str | None) -> str:
    token = (value or "").strip()
    if not token:
        return "UNKNOWN"
    return token.upper()


def normalize_failure_type(value: str | None) -> str:
    """Normalize failure type labels for robust filtering."""
    token = (value or "").strip()
    if not token:
        return ""
    folded = token.upper().replace("_", "").replace("-", "")
    if folded == "PATTERNMISMATCH":
        return "PATTERNMISMATCH"
    if folded in {"FP", "FN", "EXECUTIONERROR"}:
        return folded
    return folded


def strip_code_fences(value: str) -> str:
    text = value.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def safe_read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8-sig")
