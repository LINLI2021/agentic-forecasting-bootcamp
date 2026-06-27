"""Evaluator package exports."""

from __future__ import annotations

__all__ = ["create_critique_memo_agent", "generate_critique_memo_with_agent"]


def __getattr__(name: str):
    if name in __all__:
        from .critique_memo_agent import create_critique_memo_agent, generate_critique_memo_with_agent

        exports = {
            "create_critique_memo_agent": create_critique_memo_agent,
            "generate_critique_memo_with_agent": generate_critique_memo_with_agent,
        }
        return exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
