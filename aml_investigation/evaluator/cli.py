"""CLI entrypoint for AML evaluator commands."""

from __future__ import annotations

import logging
from pathlib import Path

import click
from dotenv import load_dotenv
from rich.logging import RichHandler

PROJECT_ROOT = Path(__file__).resolve().parents[1]

dotenv_path = PROJECT_ROOT / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)

logging.basicConfig(level=logging.INFO, format="%(message)s", handlers=[RichHandler(show_path=False)], force=True)
logging.getLogger("google_adk").setLevel(logging.WARNING)


@click.group()
def cli() -> None:
    """Evaluator CLI."""


@cli.command("evaluate")
@click.option(
    "--dataset-path",
    type=click.Path(exists=True, dir_okay=False, readable=True),
    required=True,
    help="Path to the dataset JSONL file.",
)
@click.option("--dataset-name", type=str, required=True, help="Name of the dataset to upload to Langfuse.")
@click.option(
    "--num-trials",
    type=click.IntRange(min=1, max_open=True),
    default=1,
    show_default=True,
    help="Number of repeated evaluation trials.",
)
@click.option(
    "--reliability-threshold",
    type=click.FloatRange(min=0.0, max=1.0, min_open=False, max_open=False),
    default=0.95,
    show_default=True,
    help="Consistency threshold for counting a case as reliable.",
)
@click.option(
    "--enable-critique-memos/--disable-critique-memos",
    default=True,
    show_default=True,
    help="Generate critique memos for failed case-trials.",
)
@click.option(
    "--memo-dir",
    type=click.Path(file_okay=False, dir_okay=True, writable=True, path_type=Path),
    default=PROJECT_ROOT / "memos" / "raw",
    show_default=True,
    help="Directory to store critique memo markdown files.",
)
@click.option(
    "--investigator-prompt-profile",
    type=click.Choice(["optimized", "original"], case_sensitive=False),
    default="optimized",
    show_default=True,
    help="Choose which investigator base prompt to use during evaluation runs.",
)
@click.option(
    "--enable-skill-validation/--disable-skill-validation",
    default=True,
    show_default=True,
    help="Enable the second-pass skill validation/routing stage.",
)
@click.option(
    "--agent-timeout",
    type=click.IntRange(min=1, max_open=True),
    default=300,
    show_default=True,
    help="Timeout in seconds for the AML investigation agent.",
)
@click.option(
    "--llm-judge-timeout",
    type=click.IntRange(min=1, max_open=True),
    default=120,
    show_default=True,
    help="Timeout in seconds for LLM judge and memo generation calls.",
)
@click.option(
    "--llm-judge-retries",
    type=click.IntRange(min=0, max_open=True),
    default=3,
    show_default=True,
    help="Retry attempts for LLM judge evaluations.",
)
@click.option(
    "--max-concurrent-cases",
    type=click.IntRange(min=1, max=10),
    default=5,
    show_default=True,
    help="Maximum number of concurrent cases per trial.",
)
@click.option(
    "--max-concurrent-traces",
    type=click.IntRange(min=1, max=10),
    default=5,
    show_default=True,
    help="Maximum number of concurrent trace evaluations per trial.",
)
@click.option(
    "--max-trace-wait-time",
    type=click.IntRange(min=1, max_open=True),
    default=900,
    show_default=True,
    help="Maximum seconds to wait for trace readiness.",
)
def evaluate(
    dataset_path: str,
    dataset_name: str,
    num_trials: int,
    reliability_threshold: float,
    enable_critique_memos: bool,
    memo_dir: Path,
    investigator_prompt_profile: str,
    enable_skill_validation: bool,
    llm_judge_timeout: int,
    llm_judge_retries: int,
    agent_timeout: int,
    max_concurrent_cases: int,
    max_concurrent_traces: int,
    max_trace_wait_time: int,
) -> None:
    """Run multi-trial AML evaluator flow."""
    from .evaluator import EvaluationRunConfig, run_evaluation

    config = EvaluationRunConfig(
        dataset_path=dataset_path,
        dataset_name=dataset_name,
        num_trials=num_trials,
        reliability_threshold=reliability_threshold,
        enable_critique_memos=enable_critique_memos,
        memo_dir=memo_dir,
        investigator_prompt_profile=investigator_prompt_profile,
        enable_skill_validation=enable_skill_validation,
        llm_judge_timeout=llm_judge_timeout,
        llm_judge_retries=llm_judge_retries,
        agent_timeout=agent_timeout,
        max_concurrent_cases=max_concurrent_cases,
        max_concurrent_traces=max_concurrent_traces,
        max_trace_wait_time=max_trace_wait_time,
    )
    try:
        run_evaluation(config)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc


if __name__ == "__main__":
    cli()
