"""Assembles the sequential evaluation graph and runs it for one submission.

Node order, exactly, per `02-ARCHITECTURE.md` §4:
build_context -> acquire_model_lock -> repo_understanding -> code_quality ->
innovation -> release_model_lock -> aggregate -> generate_report ->
comparative -> save_results -> cleanup.
"""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

import structlog
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_provider import get_llm_provider
from app.config import Settings
from app.core.events import EventBus
from app.core.model_queue import get_model_queue_manager
from app.models.enums import EvaluationStatus, SubmissionStatus
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.orchestration.nodes import EvaluationPipeline
from app.orchestration.state import EvaluationState
from app.pipeline.context_builder import RepoContext

logger = structlog.get_logger("evalon")


async def _get_or_create_evaluation(session: AsyncSession, submission: Submission) -> Evaluation:
    """Fetch this submission's evaluation row, or create it — the graph's actual entry point.

    Idempotent: an ARQ retry that re-enters `run_evaluation` finds the same row
    (unique on `submission_id`) rather than duplicating it.
    """
    existing = await session.scalar(select(Evaluation).where(Evaluation.submission_id == submission.id))
    if existing is not None:
        return existing
    evaluation = Evaluation(submission_id=submission.id, hackathon_id=submission.hackathon_id)
    session.add(evaluation)
    await session.flush()
    return evaluation


def _build_graph(pipeline: EvaluationPipeline):
    graph = StateGraph(EvaluationState)
    graph.add_node("build_context", pipeline.build_context_node)
    graph.add_node("acquire_model_lock", pipeline.acquire_model_lock_node)
    graph.add_node("repo_understanding", pipeline.repo_understanding_node)
    graph.add_node("code_quality", pipeline.code_quality_node)
    graph.add_node("innovation", pipeline.innovation_node)
    graph.add_node("release_model_lock", pipeline.release_model_lock_node)
    graph.add_node("aggregate", pipeline.aggregate_node)
    graph.add_node("generate_report", pipeline.generate_report_node)
    graph.add_node("comparative", pipeline.comparative_node)
    graph.add_node("save_results", pipeline.save_results_node)
    graph.add_node("cleanup", pipeline.cleanup_node)

    graph.add_edge(START, "build_context")
    graph.add_edge("build_context", "acquire_model_lock")
    graph.add_edge("acquire_model_lock", "repo_understanding")
    graph.add_edge("repo_understanding", "code_quality")
    graph.add_edge("code_quality", "innovation")
    graph.add_edge("innovation", "release_model_lock")
    graph.add_edge("release_model_lock", "aggregate")
    graph.add_edge("aggregate", "generate_report")
    graph.add_edge("generate_report", "comparative")
    graph.add_edge("comparative", "save_results")
    graph.add_edge("save_results", "cleanup")
    graph.add_edge("cleanup", END)
    return graph.compile()


async def _fail_unexpectedly(
    session: AsyncSession, bus: EventBus, channel: str, submission: Submission,
    evaluation: Evaluation, settings: Settings, exc: Exception,
) -> None:
    """Safety net for a bug in orchestration itself (not an agent failure — those never raise).

    Forces the submission to a clean terminal state and removes the clone
    directory, so a bug here can never leave a stuck `evaluating` submission
    or an orphaned clone on disk.
    """
    logger.error("evaluation_pipeline_unexpected_error", submission_id=str(submission.id), error=str(exc))
    submission.status = SubmissionStatus.FAILED
    submission.error_message = "Evaluation failed unexpectedly. The team has been notified."
    submission.evaluation_completed_at = datetime.now(timezone.utc)
    evaluation.status = EvaluationStatus.FAILED
    evaluation.completed_at = datetime.now(timezone.utc)
    await session.commit()
    await bus.publish_event(
        channel, "failed",
        {"final_score": None, "degraded": False, "message": submission.error_message},
    )
    shutil.rmtree(Path(settings.workspace_root) / str(submission.id), ignore_errors=True)


async def run_evaluation_pipeline(
    *,
    session: AsyncSession,
    bus: EventBus,
    channel: str,
    submission: Submission,
    hackathon: Hackathon,
    repo_context: RepoContext,
    settings: Settings,
) -> None:
    """Build and run the evaluation graph for one submission, start to finish."""
    evaluation = await _get_or_create_evaluation(session, submission)
    pipeline = EvaluationPipeline(
        session=session, bus=bus, channel=channel,
        llm_provider=get_llm_provider(), model_queue=get_model_queue_manager(), settings=settings,
        submission=submission, hackathon=hackathon, evaluation=evaluation,
    )
    compiled = _build_graph(pipeline)
    initial_state: EvaluationState = {
        "submission_id": str(submission.id),
        "hackathon_id": str(hackathon.id),
        "repo_context": repo_context,
        "agent_results": {},
        "errors": [],
        "completed_agents": [],
        "model_lock_acquired": False,
        "pipeline_start_time": 0.0,
    }
    try:
        await compiled.ainvoke(initial_state)
    except Exception as exc:  # noqa: BLE001 - last-resort safety net, see _fail_unexpectedly
        await pipeline.force_release_lock_if_held()
        await _fail_unexpectedly(session, bus, channel, submission, evaluation, settings, exc)
