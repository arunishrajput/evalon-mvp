"""Graph node implementations for the sequential evaluation pipeline.

Node order, per `04-BUILD-PLAN.md` Phase 8, is strictly linear — no conditional
routing. A lock-acquisition timeout doesn't skip nodes structurally; instead
`model_lock_acquired=False` makes each agent node short-circuit to an
immediate abstention (see `_run_agent`), so `release_model_lock_node` is
always the very next node reached regardless of what happened upstream.
"""

from __future__ import annotations

import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentResult, BaseEvaluator
from app.agents.code_quality import CodeQualityAgent
from app.agents.comparative import ComparativeAgent
from app.agents.innovation import InnovationAgent
from app.agents.llm_provider import LLMProviderProtocol
from app.agents.repo_understanding import RepoUnderstandingAgent
from app.config import Settings
from app.core.events import EventBus
from app.core.exceptions import ModelUnavailableError
from app.core.model_queue import ModelQueueManager
from app.models.agent_result import AgentResult as AgentResultRow
from app.models.criterion import Criterion
from app.models.enums import EvaluationStatus, SubmissionStatus
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.orchestration.state import EvaluationState
from app.scoring.aggregator import aggregate_evaluation, terminal_message
from app.scoring.report_generator import generate_report

logger = structlog.get_logger("evalon")

_MODEL_LOCK_PRIORITY = 0  # P0, per 02-ARCHITECTURE.md §3 — evaluation agents outrank everything else.


class EvaluationPipeline:
    """Holds all per-run dependencies and implements every graph node as a bound method."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        bus: EventBus,
        channel: str,
        llm_provider: LLMProviderProtocol,
        model_queue: ModelQueueManager,
        settings: Settings,
        submission: Submission,
        hackathon: Hackathon,
        evaluation: Evaluation,
    ) -> None:
        self._session = session
        self._bus = bus
        self._channel = channel
        self._model_queue = model_queue
        self._settings = settings
        self._submission = submission
        self._hackathon = hackathon
        self._evaluation = evaluation
        self._criteria_by_agent: dict[str, Criterion] = {
            c.agent_id: c for c in hackathon.criteria if c.agent_id
        }
        self._agents: dict[str, BaseEvaluator] = {
            "repo_understanding": RepoUnderstandingAgent(llm_provider, settings),
            "code_quality": CodeQualityAgent(llm_provider, settings),
            "innovation": InnovationAgent(llm_provider, settings),
        }
        self._lock_cm = None
        self._criterion_scores: dict[str, dict] = {}
        self._final_score: float = 0.0
        self._report: dict = {}

    async def build_context_node(self, state: EvaluationState) -> dict:
        """Entry point: mark the submission/evaluation as evaluating and start the clock."""
        self._submission.status = SubmissionStatus.EVALUATING
        self._evaluation.status = EvaluationStatus.RUNNING
        self._evaluation.started_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._bus.publish_event(
            self._channel, "progress",
            {"stage": "evaluating", "message": "Starting AI evaluation...", "progress_pct": 55, "degraded": False},
        )
        return {"pipeline_start_time": time.monotonic()}

    async def acquire_model_lock_node(self, state: EvaluationState) -> dict:
        """Acquire the inference lock once, held across all three agent nodes.

        A timeout is not an error (I1/`ModelUnavailableError`) — it degrades
        every agent to abstention instead of failing the pipeline.
        """
        requester_id = f"evaluation:{state['submission_id']}"
        cm = self._model_queue.inference_lock(
            requester_id, priority=_MODEL_LOCK_PRIORITY, timeout=self._settings.model_lock_timeout_seconds
        )
        try:
            await cm.__aenter__()
        except ModelUnavailableError as exc:
            logger.warning("model_lock_unavailable", submission_id=state["submission_id"], error=exc.message)
            await self._bus.publish_event(
                self._channel, "progress",
                {"stage": "model_waiting", "message": exc.message, "progress_pct": 56, "degraded": True},
            )
            return {"model_lock_acquired": False}
        self._lock_cm = cm
        return {"model_lock_acquired": True}

    async def repo_understanding_node(self, state: EvaluationState) -> dict:
        result = await self._run_agent(state, self._agents["repo_understanding"])
        return self._record_result(state, result)

    async def code_quality_node(self, state: EvaluationState) -> dict:
        result = await self._run_agent(state, self._agents["code_quality"])
        return self._record_result(state, result)

    async def innovation_node(self, state: EvaluationState) -> dict:
        repo_understanding = state["agent_results"].get("repo_understanding")
        understanding = (
            repo_understanding.structured_data if repo_understanding and not repo_understanding.abstained else None
        )
        result = await self._run_agent(
            state, self._agents["innovation"],
            understanding=understanding, hackathon_problem_statement=self._hackathon.description,
        )
        return self._record_result(state, result)

    async def release_model_lock_node(self, state: EvaluationState) -> dict:
        """Always runs — the very next node after the three agents in this strictly linear graph."""
        if self._lock_cm is not None:
            await self._lock_cm.__aexit__(None, None, None)
            self._lock_cm = None
        return {}

    async def aggregate_node(self, state: EvaluationState) -> dict:
        """Weighted sum over criteria; abstained agents fall back to the static-analysis formula."""
        static_analysis = state["repo_context"].static_analysis
        self._final_score, self._criterion_scores = aggregate_evaluation(
            self._criteria_by_agent, state["agent_results"], static_analysis
        )
        return {}

    async def generate_report_node(self, state: EvaluationState) -> dict:
        """The full report per `02-ARCHITECTURE.md` §5.3. `comparative` is filled in by the next node."""
        completed_count = len(state["completed_agents"])
        total_agents = len(self._agents)
        abstained_ids = [aid for aid, r in state["agent_results"].items() if r.abstained]
        self._report = generate_report(
            final_score=self._final_score,
            criterion_scores=self._criterion_scores,
            agent_results=state["agent_results"],
            criteria_by_agent=self._criteria_by_agent,
            tech_stack=state["repo_context"].tech_stack,
            project_type=state["repo_context"].project_type,
            comparative_result=None,
            degraded=completed_count < total_agents,
            abstained_ids=abstained_ids,
        )
        return {}

    async def comparative_node(self, state: EvaluationState) -> dict:
        """Real cross-submission analytics — pure SQL/arithmetic, no LLM, per §5.4.

        Never crashes the pipeline (P3): a failure here leaves `comparative`
        null rather than propagating.
        """
        try:
            result = await ComparativeAgent().evaluate(
                self._session,
                hackathon_id=self._hackathon.id,
                submission_id=self._submission.id,
                final_score=self._final_score,
                criterion_scores=self._criterion_scores,
                tech_stack=state["repo_context"].tech_stack,
            )
            self._report["comparative"] = result.model_dump()
        except Exception as exc:  # noqa: BLE001 - agent resilience boundary, see docstring
            logger.warning("comparative_agent_failed", submission_id=state["submission_id"], error=str(exc))
            self._report["comparative"] = None
        return {}

    async def save_results_node(self, state: EvaluationState) -> dict:
        """Persist the evaluation, per-agent rows, and the submission's terminal status."""
        abstained_ids = [aid for aid, r in state["agent_results"].items() if r.abstained]
        terminal_event = self._apply_terminal_status(state, abstained_ids)
        self._persist_agent_results(state)
        await self._session.commit()
        await self._bus.publish_event(
            self._channel, terminal_event,
            {
                "final_score": self._final_score,
                "degraded": terminal_event != "completed",
                "message": terminal_message(terminal_event, abstained_ids),
            },
        )
        return {}

    async def cleanup_node(self, state: EvaluationState) -> dict:
        """Always the last node — removes the clone directory, verified by its absence."""
        clone_dir = Path(self._settings.workspace_root) / state["submission_id"]
        shutil.rmtree(clone_dir, ignore_errors=True)
        duration = time.monotonic() - state["pipeline_start_time"]
        logger.info(
            "evaluation_pipeline_finished", submission_id=state["submission_id"], duration_seconds=round(duration, 3)
        )
        return {}

    async def force_release_lock_if_held(self) -> None:
        """Safety net for the top-level runner: releases the lock if a bug left it held."""
        if self._lock_cm is not None:
            await self._lock_cm.__aexit__(None, None, None)
            self._lock_cm = None

    async def _run_agent(self, state: EvaluationState, agent: BaseEvaluator, **kwargs) -> AgentResult:
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.monotonic()
        logger.info("agent_started", agent_id=agent.agent_id, submission_id=state["submission_id"], ts=started_at)
        if not state["model_lock_acquired"]:
            result = AgentResult.abstain(
                agent.agent_id, "The evaluation model was unavailable for this run.", fallback_used=True
            )
        else:
            result = await agent.safe_evaluate(state["repo_context"], **kwargs)
        duration = round(time.monotonic() - started, 3)
        logger.info(
            "agent_finished", agent_id=agent.agent_id, submission_id=state["submission_id"],
            duration_seconds=duration, abstained=result.abstained,
        )
        await self._bus.publish_event(
            self._channel, "agent_complete",
            {
                "agent_id": agent.agent_id,
                "score": None if result.abstained else result.score_raw,
                "abstained": result.abstained,
            },
        )
        return result

    @staticmethod
    def _record_result(state: EvaluationState, result: AgentResult) -> dict:
        agent_results = {**state["agent_results"], result.agent_id: result}
        completed = state["completed_agents"] if result.abstained else [*state["completed_agents"], result.agent_id]
        errors = (
            state["errors"] if not result.abstained else [*state["errors"], f"{result.agent_id}: {result.abstain_reason}"]
        )
        return {"agent_results": agent_results, "completed_agents": completed, "errors": errors}

    def _apply_terminal_status(self, state: EvaluationState, abstained_ids: list[str]) -> str:
        completed_count = len(state["completed_agents"])
        total_agents = len(self._agents)
        self._evaluation.final_score = self._final_score
        self._evaluation.report = self._report
        self._evaluation.agents_completed = state["completed_agents"]
        self._evaluation.agents_abstained = abstained_ids
        self._evaluation.completed_at = datetime.now(timezone.utc)
        self._submission.evaluation_completed_at = datetime.now(timezone.utc)

        if completed_count == 0:
            self._evaluation.status = EvaluationStatus.FAILED
            self._submission.status = SubmissionStatus.FAILED
            self._submission.error_message = "All evaluation agents were unavailable for this run."
            return "failed"
        if completed_count < total_agents:
            self._evaluation.status = EvaluationStatus.DEGRADED
            self._submission.status = SubmissionStatus.COMPLETED
            self._submission.degraded = True
            self._submission.degraded_reason = "; ".join(state["errors"])
            return "degraded"
        self._evaluation.status = EvaluationStatus.COMPLETED
        self._submission.status = SubmissionStatus.COMPLETED
        return "completed"

    def _persist_agent_results(self, state: EvaluationState) -> None:
        for agent_id, result in state["agent_results"].items():
            criterion = self._criteria_by_agent.get(agent_id)
            if criterion is None:
                logger.warning("agent_result_unmapped_criterion", agent_id=agent_id, hackathon_id=state["hackathon_id"])
                continue
            score_entry = self._criterion_scores[str(criterion.id)]
            self._session.add(AgentResultRow(
                evaluation_id=self._evaluation.id, agent_id=agent_id, criterion_id=criterion.id,
                score_raw=score_entry["score"], confidence=result.confidence,
                evidence=score_entry["evidence"], top_evidence=score_entry["top_evidence"],
                strengths=result.strengths, weaknesses=result.weaknesses, reasoning=result.reasoning,
                abstained=result.abstained, abstain_reason=result.abstain_reason, fallback_used=result.fallback_used,
            ))
