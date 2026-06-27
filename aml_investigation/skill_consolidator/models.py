"""Data models used by the skill consolidator."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field


class SkillDraftOutput(BaseModel):
    """Structured LLM output used to build one pattern skill file.
    """

    pattern_type: str = Field(..., description="AML pattern this skill is for")
    pattern_signature: list[str] = Field(default_factory=list)
    required_queries: list[str] = Field(default_factory=list)
    decision_gates: list[str] = Field(default_factory=list)
    false_positive_guard: list[str] = Field(default_factory=list)
    false_negative_guard: list[str] = Field(default_factory=list)
    evidence_packaging: list[str] = Field(default_factory=list)
    common_confusions: list[str] = Field(default_factory=list)


@dataclass(slots=True)
class PatternConsolidationResult:
    """Simple summary of the consolidation result for one pattern.
    """

    pattern_type: str
    memo_count: int
    status: str
    operation: str
    skill_path: Path
    error: str | None = None
