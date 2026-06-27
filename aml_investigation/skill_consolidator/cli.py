"""CLI entrypoint for skill consolidation commands."""

from __future__ import annotations

from pathlib import Path

import click

try:
    from .skill_consolidator import (
        DEFAULT_MEMO_DIR,
        DEFAULT_MEMO_INDEX_PATH,
        DEFAULT_PROMPT_PATH,
        DEFAULT_SKILL_DIR,
        PROJECT_ROOT,
        logger,
    )
    from .skill_consolidator import run_skill_consolidation
except ImportError:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from skill_consolidator.skill_consolidator import (  # type: ignore[no-redef]
        DEFAULT_MEMO_DIR,
        DEFAULT_MEMO_INDEX_PATH,
        DEFAULT_PROMPT_PATH,
        DEFAULT_SKILL_DIR,
        PROJECT_ROOT,
        logger,
    )
    from skill_consolidator.skill_consolidator import run_skill_consolidation  # type: ignore[no-redef]


@click.command("consolidate-skills")
@click.option(
    "--memo-dir",
    type=click.Path(file_okay=False, dir_okay=True, path_type=Path),
    default=DEFAULT_MEMO_DIR,
    show_default=True,
    help="Directory with raw memo markdown files.",
)
@click.option(
    "--memo-index-path",
    type=click.Path(file_okay=True, dir_okay=False, path_type=Path),
    default=DEFAULT_MEMO_INDEX_PATH,
    show_default=True,
    help="Path to memo index JSONL file.",
)
@click.option(
    "--selected-memo-ids-file",
    type=click.Path(file_okay=True, dir_okay=False, exists=True, path_type=Path),
    default=None,
    help="Optional file listing memo IDs (one per line) to include.",
)
@click.option(
    "--pattern",
    "patterns",
    multiple=True,
    help="Pattern filter (repeatable). Example: --pattern FAN-OUT --pattern STACK",
)
@click.option(
    "--skill-dir",
    type=click.Path(file_okay=False, dir_okay=True, path_type=Path),
    default=DEFAULT_SKILL_DIR,
    show_default=True,
    help="Directory where pattern skill files are written.",
)
@click.option(
    "--skill-consolidator-prompt-path",
    type=click.Path(file_okay=True, dir_okay=False, path_type=Path),
    default=DEFAULT_PROMPT_PATH,
    show_default=True,
    help="Path to skill consolidator prompt file.",
)
@click.option(
    "--llm-timeout",
    type=click.IntRange(min=1, max_open=True),
    default=120,
    show_default=True,
    help="Timeout (seconds) for skill consolidator LLM calls.",
)
@click.option(
    "--max-memos-per-pattern",
    type=click.IntRange(min=1, max_open=True),
    default=40,
    show_default=True,
    help="Max memo samples sent to the consolidator per pattern.",
)
@click.option(
    "--enable-tracing/--disable-tracing",
    default=True,
    show_default=True,
    help="Enable Langfuse tracing for skill consolidator agent.",
)
def consolidate_skills_command(
    memo_dir: Path,
    memo_index_path: Path,
    selected_memo_ids_file: Path | None,
    patterns: tuple[str, ...],
    skill_dir: Path,
    skill_consolidator_prompt_path: Path,
    llm_timeout: int,
    max_memos_per_pattern: int,
    enable_tracing: bool,
) -> None:
    """Consolidate critique memos into per-pattern SKILL.md drafts."""
    memo_dir = memo_dir if memo_dir.is_absolute() else (PROJECT_ROOT / memo_dir).resolve()
    memo_index_path = (
        memo_index_path if memo_index_path.is_absolute() else (PROJECT_ROOT / memo_index_path).resolve()
    )
    selected_memo_ids_file = (
        selected_memo_ids_file
        if selected_memo_ids_file is None or selected_memo_ids_file.is_absolute()
        else (PROJECT_ROOT / selected_memo_ids_file).resolve()
    )
    skill_dir = skill_dir if skill_dir.is_absolute() else (PROJECT_ROOT / skill_dir).resolve()
    skill_consolidator_prompt_path = (
        skill_consolidator_prompt_path
        if skill_consolidator_prompt_path.is_absolute()
        else (PROJECT_ROOT / skill_consolidator_prompt_path).resolve()
    )

    logger.info("Loading memos from: %s", memo_dir)
    logger.info("Memo index path: %s", memo_index_path)
    if patterns:
        logger.info("Pattern filters: %s", ", ".join(patterns))

    try:
        results, report_path = run_skill_consolidation(
            memo_dir=memo_dir,
            memo_index_path=memo_index_path,
            selected_memo_ids_file=selected_memo_ids_file,
            patterns=patterns,
            skill_dir=skill_dir,
            skill_consolidator_prompt_path=skill_consolidator_prompt_path,
            llm_timeout=llm_timeout,
            max_memos_per_pattern=max_memos_per_pattern,
            enable_tracing=enable_tracing,
        )

        success_count = sum(1 for result in results if result.status == "success")
        logger.info(
            "Skill consolidation complete. successful_patterns=%d total_patterns=%d report=%s",
            success_count,
            len(results),
            report_path,
        )
    except Exception as exc:
        logger.exception(
            "Skill consolidation failed. memo_dir=%s skill_dir=%s",
            memo_dir,
            skill_dir,
        )
        if isinstance(exc, click.ClickException):
            raise
        raise click.ClickException(str(exc))


@click.group()
def cli() -> None:
    """Skill consolidator CLI."""


cli.add_command(consolidate_skills_command)


if __name__ == "__main__":
    cli()
