"""Tests for the sequential evaluation graph: the three properties the phase's gate checks.

Uses `fakeredis` for both the event bus and the model lock (matching the
`test_core` precedent), and `FakeLLMProvider` for real, schema-valid (but
canned) agent output — so these run in milliseconds with no live Ollama.
"""

from __future__ import annotations

from pathlib import Path

from fakeredis import FakeAsyncRedis
from sqlalchemy import select

from app.agents.code_quality import CodeQualityAgent
from app.agents.llm_provider import FakeLLMProvider
from app.config import get_settings
from app.core.events import EventBus
from app.core.model_queue import ModelQueueManager
from app.models.agent_result import AgentResult as AgentResultRow
from app.models.enums import EvaluationStatus, SubmissionStatus
from app.models.evaluation import Evaluation
from app.orchestration.graph import run_evaluation_pipeline
from tests.test_agents.conftest import make_repo_context


def _channel(submission) -> str:
    return f"evalon:progress:{submission.id}"


def _fresh_model_queue() -> ModelQueueManager:
    return ModelQueueManager(
        redis_client=FakeAsyncRedis(), ollama_base_url="http://ollama.invalid:11434", embed_coexist=True
    )


def _patch_fake_provider(monkeypatch, model_queue: ModelQueueManager) -> None:
    monkeypatch.setattr("app.orchestration.graph.get_llm_provider", lambda: FakeLLMProvider())
    monkeypatch.setattr("app.orchestration.graph.get_model_queue_manager", lambda: model_queue)


async def _fetch_evaluation(db_session, submission) -> Evaluation:
    return await db_session.scalar(select(Evaluation).where(Evaluation.submission_id == submission.id))


async def test_full_pipeline_completes_with_fake_provider(db_session, hackathon, submission, monkeypatch) -> None:
    _patch_fake_provider(monkeypatch, _fresh_model_queue())

    await run_evaluation_pipeline(
        session=db_session, bus=EventBus(redis_client=FakeAsyncRedis()), channel=_channel(submission),
        submission=submission, hackathon=hackathon, repo_context=make_repo_context(), settings=get_settings(),
    )

    evaluation = await _fetch_evaluation(db_session, submission)
    assert evaluation.status == EvaluationStatus.COMPLETED
    assert evaluation.final_score is not None
    assert set(evaluation.agents_completed) == {"repo_understanding", "code_quality", "innovation"}
    assert evaluation.agents_abstained == []
    assert submission.status == SubmissionStatus.COMPLETED
    assert submission.degraded is False

    rows = (
        await db_session.scalars(select(AgentResultRow).where(AgentResultRow.evaluation_id == evaluation.id))
    ).all()
    assert len(rows) == 3
    for row in rows:
        assert row.evidence  # every criterion score traces to evidence — I3


def _raise_deliberately(self, repo_context, **kwargs):
    raise RuntimeError("deliberate injected failure for the resilience gate")


async def test_injected_exception_in_code_quality_still_completes_degraded(
    db_session, hackathon, submission, monkeypatch
) -> None:
    """Proves I2/P3: an agent that raises never crashes the pipeline, and I3 still holds."""
    monkeypatch.setattr(CodeQualityAgent, "_build_prompt", _raise_deliberately)
    _patch_fake_provider(monkeypatch, _fresh_model_queue())

    await run_evaluation_pipeline(
        session=db_session, bus=EventBus(redis_client=FakeAsyncRedis()), channel=_channel(submission),
        submission=submission, hackathon=hackathon, repo_context=make_repo_context(), settings=get_settings(),
    )

    evaluation = await _fetch_evaluation(db_session, submission)
    assert evaluation.status == EvaluationStatus.DEGRADED
    assert evaluation.final_score is not None
    assert float(evaluation.final_score) > 0
    assert evaluation.agents_abstained == ["code_quality"]
    assert submission.degraded is True
    assert "code_quality" in submission.degraded_reason

    code_quality_agent_result = next(
        r for r in evaluation.report["agent_results"] if r["agent_id"] == "code_quality"
    )
    assert code_quality_agent_result["derivation"] == "fallback"
    assert code_quality_agent_result["evidence"]  # non-empty, per I3

    code_quality_criterion = next(
        c for c in evaluation.report["scores"]["by_criterion"] if c["criterion"] == "Code Quality"
    )
    assert code_quality_criterion["derivation"] == "fallback"
    assert code_quality_criterion["score"] > 0


async def test_lock_timeout_abstains_all_three_and_reaches_cleanup(
    db_session, hackathon, submission, monkeypatch
) -> None:
    """Proves I1's degrade-not-crash path: a busy lock still ends at cleanup, evidence-backed."""
    settings = get_settings().model_copy(update={"model_lock_timeout_seconds": 0.2})
    model_queue = _fresh_model_queue()
    _patch_fake_provider(monkeypatch, model_queue)

    clone_dir = Path(settings.workspace_root) / str(submission.id)
    clone_dir.mkdir(parents=True, exist_ok=True)
    (clone_dir / "marker.txt").write_text("placeholder clone content")

    async with model_queue.inference_lock("someone-else-holding-the-lock", priority=0, timeout=5):
        await run_evaluation_pipeline(
            session=db_session, bus=EventBus(redis_client=FakeAsyncRedis()), channel=_channel(submission),
            submission=submission, hackathon=hackathon, repo_context=make_repo_context(), settings=settings,
        )

    evaluation = await _fetch_evaluation(db_session, submission)
    assert set(evaluation.agents_abstained) == {"repo_understanding", "code_quality", "innovation"}
    assert evaluation.status == EvaluationStatus.FAILED
    assert evaluation.final_score is not None  # fallback-derived, never null
    assert submission.status == SubmissionStatus.FAILED
    assert not clone_dir.exists()  # cleanup_node ran despite total agent failure

    rows = (
        await db_session.scalars(select(AgentResultRow).where(AgentResultRow.evaluation_id == evaluation.id))
    ).all()
    assert len(rows) == 3
    assert all(row.abstained for row in rows)
    assert all(row.evidence for row in rows)  # fallback scores are still evidence-backed
