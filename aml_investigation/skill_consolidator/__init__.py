"""Skill consolidator package exports."""

from __future__ import annotations

from typing import Any

__all__ = ["consolidate_skills_command", "run_skill_consolidation"]


def __getattr__(name: str) -> Any:
    if name == "consolidate_skills_command":
        from .cli import consolidate_skills_command

        return consolidate_skills_command
    if name == "run_skill_consolidation":
        from .skill_consolidator import run_skill_consolidation

        return run_skill_consolidation
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
