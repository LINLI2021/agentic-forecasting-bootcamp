"""Skill consolidation orchestration and compatibility exports."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from rich.logging import RichHandler
from evaluator.models import CritiqueMemoRecord

PROJECT_ROOT = Path(__file__).resolve().parents[1]
dotenv_path = PROJECT_ROOT / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)

logging.basicConfig(level=logging.INFO, format="%(message)s", handlers=[RichHandler(show_path=False)], force=True)
logging.getLogger("google_adk").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

DEFAULT_PROMPT_PATH = PROJECT_ROOT / "prompts" / "skill_consolidator_prompt.md"
DEFAULT_MEMO_DIR = PROJECT_ROOT / "memos" / "raw"
DEFAULT_MEMO_INDEX_PATH = PROJECT_ROOT / "memos" / "index.jsonl"
DEFAULT_SKILL_DIR = PROJECT_ROOT / "skills" / "aml_patterns"
DEFAULT_REPORT_DIR = PROJECT_ROOT / "report"
ALLOWED_FAILURE_TYPES_FOR_SKILLS = frozenset({"FP", "FN", "PATTERNMISMATCH"})

from .memo_loader import load_memos
from .models import PatternConsolidationResult, SkillDraftOutput
from .reporting import write_consolidation_report
from .utils import normalize_failure_type, normalize_pattern, sanitize_token
from .runner import (
        build_prompt_for_pattern,
        load_base_prompt,
        parse_skill_output,
        run_skill_agent,
        write_skill_package,
    )

def run_skill_consolidation(
    *,
    memo_dir: Path,
    memo_index_path: Path,
    selected_memo_ids_file: Path | None,
    patterns: tuple[str, ...],
    skill_dir: Path,
    skill_consolidator_prompt_path: Path,
    llm_timeout: int,
    max_memos_per_pattern: int,
    enable_tracing: bool,
) -> tuple[list[PatternConsolidationResult], Path]:
    """Run consolidation end-to-end and return results with report path."""
    
    memos = load_memos(
        memo_dir=memo_dir,
        memo_index_path=memo_index_path,
        selected_memo_ids_file=selected_memo_ids_file,
        patterns=patterns,
    )

    total_loaded_memos = len(memos)
    memos = [
        memo
        for memo in memos
        if normalize_failure_type(memo.failure_type) in ALLOWED_FAILURE_TYPES_FOR_SKILLS
    ]
    filtered_out_count = total_loaded_memos - len(memos)
    if filtered_out_count > 0:
        logger.info(
            "Filtered out %d memo(s) with unsupported failure types. Allowed types: FP, FN, PatternMismatch.",
            filtered_out_count,
        )

    if not memos:
        logger.warning(
            "No eligible critique memos found for consolidation after applying filters "
            "(allowed failure types: FP, FN, PatternMismatch). Writing empty consolidation report."
        )
        report_path = write_consolidation_report(
            report_dir=DEFAULT_REPORT_DIR,
            memo_dir=memo_dir,
            skill_dir=skill_dir,
            results=[],
        )
        return [], report_path

    grouped: dict[str, list[CritiqueMemoRecord]] = defaultdict(list)
    for memo in memos:
        grouped[normalize_pattern(memo.pattern_type_expected)].append(memo)

    prompt_template = load_base_prompt(skill_consolidator_prompt_path)
    results: list[PatternConsolidationResult] = []

    for pattern_type in sorted(grouped.keys()):
        pattern_memos = grouped[pattern_type][:max_memos_per_pattern]
        logger.info(
            "Consolidating pattern %s with %d memos",
            pattern_type,
            len(pattern_memos),
        )
        prompt_text = build_prompt_for_pattern(
            base_prompt=prompt_template,
            pattern_type=pattern_type,
            memos=pattern_memos,
        )

        try:
            llm_output = asyncio.run(
                run_skill_agent(
                    prompt_text=prompt_text,
                    timeout_sec=llm_timeout,
                    instructions=prompt_template,
                    enable_tracing=enable_tracing,
                )
            )
            draft = parse_skill_output(llm_output)
        except Exception as exc:
            logger.warning(
                "Skill consolidation LLM output failed for pattern %s. Skipping pattern. Error: %s",
                pattern_type,
                exc,
            )
            results.append(
                PatternConsolidationResult(
                    pattern_type=pattern_type,
                    memo_count=len(pattern_memos),
                    status="failed",
                    operation="none",
                    skill_path=(skill_dir / sanitize_token(pattern_type) / "SKILL.md").resolve(),
                    error=str(exc),
                )
            )
            continue

        try:
            skill_path, operation = write_skill_package(
                skill_dir=skill_dir,
                pattern_type=pattern_type,
                draft=draft,
            )
            results.append(
                PatternConsolidationResult(
                    pattern_type=pattern_type,
                    memo_count=len(pattern_memos),
                    status="success",
                    operation=operation,
                    skill_path=skill_path,
                )
            )
        except Exception as exc:
            results.append(
                PatternConsolidationResult(
                    pattern_type=pattern_type,
                    memo_count=len(pattern_memos),
                    status="failed",
                    operation="none",
                    skill_path=(skill_dir / sanitize_token(pattern_type) / "SKILL.md").resolve(),
                    error=str(exc),
                )
            )

    report_path = write_consolidation_report(
        report_dir=DEFAULT_REPORT_DIR,
        memo_dir=memo_dir,
        skill_dir=skill_dir,
        results=results,
    )
    return results, report_path

__all__ = [
    "ALLOWED_FAILURE_TYPES_FOR_SKILLS",
    "CritiqueMemoRecord",
    "DEFAULT_MEMO_DIR",
    "DEFAULT_MEMO_INDEX_PATH",
    "DEFAULT_PROMPT_PATH",
    "DEFAULT_REPORT_DIR",
    "DEFAULT_SKILL_DIR",
    "PROJECT_ROOT",
    "PatternConsolidationResult",
    "SkillDraftOutput",
    "load_memos",
    "logger",
    "run_skill_consolidation",
    "write_consolidation_report",
]
