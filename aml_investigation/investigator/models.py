"""Structured models for two-pass AML investigation and skill validation."""

from __future__ import annotations

from typing import Any

from aieng.agent_evals.aml_investigation.data import LaunderingPattern
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InvestigationEvidenceBundle(BaseModel):
    """Compact bundle of evidence passed into the validation step."""

    model_config = ConfigDict(extra="ignore")

    case_input: dict[str, Any] = Field(..., description="Original case payload.")
    first_pass_output: dict[str, Any] = Field(
        default_factory=dict,
        description="The investigator output being validated by skill checks.",
    )
    candidate_patterns: list[LaunderingPattern] = Field(
        default_factory=list, description="Shortlist of candidate patterns to validate."
    )

    @field_validator("candidate_patterns", mode="before")
    @classmethod
    def _normalize_candidate_patterns(cls, value: Any) -> list[Any]:
        """Normalize nullable candidate pattern payloads to an iterable list."""
        if value is None:
            return []
        return value

    @field_validator("first_pass_output", mode="before")
    @classmethod
    def _normalize_first_pass_output(cls, value: Any) -> dict[str, Any]:
        """Keep first-pass evidence available for the validator payload."""
        return value if isinstance(value, dict) else {}


class CandidateSkillAssessment(BaseModel):
    """Validator assessment for a single candidate skill."""

    model_config = ConfigDict(extra="ignore")

    pattern: str = Field(default="", description="Candidate AML pattern assessed by this score.")
    score: float = Field(..., ge=0.0, le=1.0, description="Confidence-like validation score.")
    rationale: str = Field(default="", description="Short explanation for the assessment.")

    @model_validator(mode="before")
    @classmethod
    def _normalize_aliases(cls, value: Any) -> Any:
        """Accept common model-emitted aliases while preserving canonical fields."""
        if not isinstance(value, dict):
            return value
        normalized = dict(value)
        if "pattern" not in normalized:
            for key in ("candidate_pattern", "pattern_type", "final_pattern"):
                if normalized.get(key):
                    normalized["pattern"] = normalized[key]
                    break
        if "rationale" not in normalized:
            for key in ("reason", "explanation", "assessment", "justification"):
                if normalized.get(key):
                    normalized["rationale"] = normalized[key]
                    break
        return normalized


class ValidatedInvestigationDecision(BaseModel):
    """Final validated decision returned by the second-pass validator."""

    model_config = ConfigDict(extra="ignore")

    summary_narrative: str = Field(default="", description="Final analyst narrative after skill-based validation.")
    is_laundering: bool = Field(default=False, description="Final laundering verdict.")
    pattern_type: LaunderingPattern = Field(
        default=LaunderingPattern.NONE,
        description="The final AML pattern selected by skill validation.",
    )
    pattern_description: str = Field(default="", description="Short pattern description.")
    flagged_transaction_ids: str = Field(
        default="", description="Comma-separated transaction IDs for the suspicious chain."
    )

    @model_validator(mode="before")
    @classmethod
    def _normalize_aliases(cls, value: Any) -> Any:
        """Accept common proxy-model aliases for the final decision payload."""
        if not isinstance(value, dict):
            return value
        normalized = dict(value)
        if "pattern_type" not in normalized:
            for key in ("final_pattern", "selected_pattern", "pattern", "predicted_pattern"):
                if normalized.get(key):
                    normalized["pattern_type"] = normalized[key]
                    break
        if "summary_narrative" not in normalized:
            for key in (
                "summary",
                "narrative",
                "final_rationale",
                "rationale",
                "explanation",
                "reason",
                "decision_rationale",
            ):
                if normalized.get(key):
                    normalized["summary_narrative"] = normalized[key]
                    break
        if "pattern_description" not in normalized:
            for key in ("description", "pattern_rationale", "selected_pattern_rationale", "final_rationale", "rationale"):
                if normalized.get(key):
                    normalized["pattern_description"] = normalized[key]
                    break
        if "flagged_transaction_ids" not in normalized:
            for key in ("flagged_transactions", "transaction_ids", "selected_transaction_ids"):
                if key in normalized:
                    normalized["flagged_transaction_ids"] = normalized[key]
                    break
        if "is_laundering" not in normalized and normalized.get("pattern_type"):
            normalized["is_laundering"] = str(normalized["pattern_type"]).strip().upper() != "NONE"
        return normalized

    @field_validator("flagged_transaction_ids", mode="before")
    @classmethod
    def _normalize_flagged_transaction_ids(cls, value: Any) -> str:
        """Accept null or list-like values without raising downstream iteration errors."""
        if value is None:
            return ""
        if isinstance(value, (list, tuple, set)):
            return ",".join(str(item) for item in value if item is not None)
        return str(value)


__all__ = [
    "CandidateSkillAssessment",
    "InvestigationEvidenceBundle",
    "ValidatedInvestigationDecision",
]
