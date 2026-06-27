"""Evaluator data models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CritiqueFailureType(str, Enum):
    """Allowed failure categories for evaluator critique memos."""

    FP = "FP"
    FN = "FN"
    PATTERN_MISMATCH = "PatternMismatch"
    EXECUTION_ERROR = "ExecutionError"


class CritiqueMemoModel(BaseModel):
    """Canonical critique memo payload used by evaluator workflows."""

    model_config = ConfigDict(extra="forbid")

    memo_id: str = Field(..., description="Unique memo identifier")
    created_at: str = Field(..., description="Timestamp in ISO-like format")
    dataset_name: str = Field(..., description="Evaluation dataset name")
    case_id: str = Field(..., description="Case identifier")
    trial_index: int = Field(..., ge=1, description="1-based trial index")
    pattern_type_expected: str = Field(..., description="Expected laundering pattern")
    pattern_type_predicted: str = Field(..., description="Predicted laundering pattern")
    failure_type: CritiqueFailureType = Field(..., description="Failure category")
    evidence_summary: str = Field(..., description="Evidence summary from outputs and metrics")
    root_cause_hypothesis: str = Field(..., description="Likely root cause")
    recommended_fix_actions: str = Field(..., description="Concrete actions to reduce recurrence")
    candidate_skill_patch: str = Field(..., description="Suggested patch text for pattern skill")

    @field_validator("failure_type", mode="before")
    @classmethod
    def _normalize_failure_type(cls, value: Any) -> Any:
        """Accept both canonical enum values and legacy stringified enum names."""
        if isinstance(value, CritiqueFailureType):
            return value
        if value is None:
            return value

        token = str(value).strip()
        if not token:
            return token

        if token.startswith("CritiqueFailureType."):
            token = token.split(".", 1)[1]

        folded = token.upper().replace("_", "").replace("-", "")
        legacy_map = {
            "FP": CritiqueFailureType.FP,
            "FN": CritiqueFailureType.FN,
            "PATTERNMISMATCH": CritiqueFailureType.PATTERN_MISMATCH,
            "EXECUTIONERROR": CritiqueFailureType.EXECUTION_ERROR,
        }
        return legacy_map.get(folded, token)

    def to_dict(self) -> dict[str, Any]:
        """Compatibility helper for existing serialization call sites."""
        return self.model_dump(mode="json")

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "CritiqueMemoModel":
        """Compatibility helper for existing parsing call sites."""
        return cls.model_validate(payload)


class CritiqueMemoRecord(CritiqueMemoModel):
    """Critique memo plus source-path metadata for consolidation workflows."""

    source_path: Path | None = None


CritiqueMemo = CritiqueMemoModel


@dataclass(slots=True)
class TrialCaseOutcome:
    """Per-case outcome for one trial."""

    trial_index: int
    case_id: str
    trial_pass: bool
    expected_is_laundering: bool | None
    predicted_is_laundering: bool | None
    pattern_type_expected: str
    pattern_type_predicted: str
    failure_type: CritiqueFailureType | None
