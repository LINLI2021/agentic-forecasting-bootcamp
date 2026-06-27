"""Evaluator workflow orchestration."""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from aieng.agent_evals.aml_investigation.graders import (
    item_level_deterministic_grader,
    run_level_grader,
    trace_deterministic_grader,
)
from aieng.agent_evals.aml_investigation.task import AmlInvestigationTask
from aieng.agent_evals.async_client_manager import AsyncClientManager
from aieng.agent_evals.db_manager import DbManager
from aieng.agent_evals.evaluation import TraceWaitConfig
from aieng.agent_evals.evaluation.experiment import run_experiment_with_trace_evals
from aieng.agent_evals.evaluation.graders import (
    create_llm_as_judge_evaluator,
    create_trace_groundedness_evaluator,
)
from aieng.agent_evals.evaluation.graders.config import LLMRequestConfig
from aieng.agent_evals.langfuse import upload_dataset_to_langfuse

from investigator.investigator import (
    ANALYST_PROMPT_PATH,
    ORIGINAL_ANALYST_PROMPT_PATH,
    create_aml_investigation_agent,
)

from .reporting import (
    _compute_memo_metrics,
    _compute_reliability_summary,
    write_markdown_report,
)
from .results import collect_trial_outcomes, log_failed_trace_urls

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUBRIC_PATH = PROJECT_ROOT / "rubrics" / "narrative_pattern_quality.md"

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class EvaluationRunConfig:
    """Inputs for a full evaluator run."""

    dataset_path: str
    dataset_name: str
    num_trials: int
    reliability_threshold: float
    enable_critique_memos: bool
    memo_dir: Path
    investigator_prompt_profile: str
    enable_skill_validation: bool
    llm_judge_timeout: int
    llm_judge_retries: int
    agent_timeout: int
    max_concurrent_cases: int
    max_concurrent_traces: int
    max_trace_wait_time: int

def run_evaluation(config: EvaluationRunConfig) -> Path:
    """Run the full multi-trial evaluator workflow."""
    raw_aml_db_path = os.getenv("AML_DB__DATABASE")
    if raw_aml_db_path and not Path(raw_aml_db_path).is_absolute():
        os.environ["AML_DB__DATABASE"] = str((PROJECT_ROOT / raw_aml_db_path).resolve())

    client_manager = AsyncClientManager.get_instance()

    try:
        if not RUBRIC_PATH.exists():
            raise FileNotFoundError(f"Rubric file not found: {RUBRIC_PATH}")

        memo_root = config.memo_dir if config.memo_dir.is_absolute() else (PROJECT_ROOT / config.memo_dir).resolve()
        memo_root.mkdir(parents=True, exist_ok=True)

        asyncio.run(upload_dataset_to_langfuse(config.dataset_path, config.dataset_name, close_after=False))

        db_policy = DbManager().aml_db().policy
        deterministic_trace_grader = partial(trace_deterministic_grader, db_policy=db_policy)
        selected_prompt_path = (
            ORIGINAL_ANALYST_PROMPT_PATH
            if config.investigator_prompt_profile.lower() == "original"
            else ANALYST_PROMPT_PATH
        )

        trial_results = []
        all_outcomes = []
        all_memos = []

        for trial_index in range(1, config.num_trials + 1):
            logger.info("Running trial %d/%d ...", trial_index, config.num_trials)
            narrative_quality_evaluator = create_llm_as_judge_evaluator(
                name="narrative_quality",
                rubric_markdown=str(RUBRIC_PATH),
                model_config=LLMRequestConfig(
                    timeout_sec=config.llm_judge_timeout,
                    retry_max_attempts=config.llm_judge_retries,
                ),
            )
            trace_groundedness_evaluator = create_trace_groundedness_evaluator(
                model_config=LLMRequestConfig(
                    timeout_sec=config.llm_judge_timeout,
                    retry_max_attempts=config.llm_judge_retries,
                )
            )

            trial_agent = create_aml_investigation_agent(
                timeout_sec=config.agent_timeout,
                prompt_path=selected_prompt_path,
            )
            trial_task = AmlInvestigationTask(
                agent=trial_agent,
                enable_skill_validation=config.enable_skill_validation,
                run_label=f"trial {trial_index}/{config.num_trials}",
            )
            try:
                results = run_experiment_with_trace_evals(
                    dataset_name=config.dataset_name,
                    name=f"AML Investigation Evaluation (Trial {trial_index})",
                    task=trial_task,
                    evaluators=[item_level_deterministic_grader, narrative_quality_evaluator],
                    trace_evaluators=[deterministic_trace_grader, trace_groundedness_evaluator],
                    run_evaluators=[run_level_grader],
                    max_concurrency=config.max_concurrent_cases,
                    trace_max_concurrency=config.max_concurrent_traces,
                    trace_wait=TraceWaitConfig(max_wait_sec=config.max_trace_wait_time),
                    metadata={
                        "trial_index": trial_index,
                        "num_trials": config.num_trials,
                        "skill_routing_enabled": config.enable_skill_validation,
                        "investigator_prompt_profile": config.investigator_prompt_profile,
                    },
                )
            finally:
                try:
                    asyncio.run(trial_task.close())
                except Exception as close_exc:
                    logger.warning("Trial task close failed: %s", close_exc)
            log_failed_trace_urls(results)
            trial_results.append(results)

            trial_outcomes, trial_memos = collect_trial_outcomes(
                dataset_name=config.dataset_name,
                trial_index=trial_index,
                results=results,
                enable_critique_memos=config.enable_critique_memos,
                llm_timeout_sec=config.llm_judge_timeout,
                trace_wait_max_sec=config.max_trace_wait_time,
                memo_root=memo_root,
            )
            all_outcomes.extend(trial_outcomes)
            all_memos.extend(trial_memos)

            logger.info(
                "Trial %d complete: cases=%d, failures=%d, memos=%d",
                trial_index,
                len(trial_outcomes),
                sum(1 for outcome in trial_outcomes if outcome.failure_type is not None),
                len(trial_memos),
            )

        per_case_summary, reliability_summary = _compute_reliability_summary(
            outcomes=all_outcomes,
            reliability_threshold=config.reliability_threshold,
        )
        memo_metrics = _compute_memo_metrics(all_memos)

        report_path = write_markdown_report(
            dataset_name=config.dataset_name,
            dataset_path=config.dataset_path,
            num_trials=config.num_trials,
            investigator_prompt_profile=config.investigator_prompt_profile,
            reliability_summary=reliability_summary,
            per_case_summary=per_case_summary,
            memo_metrics=memo_metrics,
            trial_results=trial_results,
            outcomes=all_outcomes,
        )
        logger.info("Evaluation complete. Markdown report written to: %s", report_path)
        return report_path
    except Exception as exc:
        logger.exception(
            "Evaluation failed. dataset_name=%s dataset_path=%s num_trials=%d",
            config.dataset_name,
            config.dataset_path,
            config.num_trials,
        )
        raise
    finally:
        try:
            asyncio.run(client_manager.close())
        except Exception as close_exc:
            logger.warning("Client manager close at end of evaluation failed: %s", close_exc)
