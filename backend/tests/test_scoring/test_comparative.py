"""Tests for `app/agents/comparative.py`: pool stats, rank/percentile, `sufficient_data`.

Uses the real Postgres test transaction (`db_session`), not fakes — this
agent is pure SQL + arithmetic against real rows, so the DB is the thing
under test.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.comparative import ComparativeAgent, recompute_pool
from app.models.enums import EvaluationStatus, SubmissionStatus, UserRole
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.models.user import User


async def _add_completed_submission(
    db_session: AsyncSession, hackathon: Hackathon, *, final_score: float, tech_stack: list[str]
) -> Submission:
    user = User(email=f"peer-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add(user)
    await db_session.flush()

    submission = Submission(
        hackathon_id=hackathon.id, user_id=user.id, repo_url="https://github.com/example/peer",
        status=SubmissionStatus.COMPLETED, tech_stack=tech_stack,
    )
    db_session.add(submission)
    await db_session.flush()

    db_session.add(Evaluation(
        submission_id=submission.id, hackathon_id=hackathon.id,
        status=EvaluationStatus.COMPLETED, final_score=Decimal(str(final_score)),
    ))
    await db_session.flush()
    return submission


async def test_sufficient_data_true_with_pool_of_one(db_session: AsyncSession, hackathon: Hackathon) -> None:
    """Pool of 1 (self only, no peers yet) -> still sufficient; every participant gets a comparison card."""
    result = await ComparativeAgent().evaluate(
        db_session, hackathon_id=hackathon.id, submission_id=uuid.uuid4(),
        final_score=70.0, criterion_scores={}, tech_stack=["Python"],
    )
    assert result.total_submissions_in_pool == 1
    assert result.sufficient_data is True


async def test_sufficient_data_true_with_pool_of_two(db_session: AsyncSession, hackathon: Hackathon) -> None:
    await _add_completed_submission(db_session, hackathon, final_score=50.0, tech_stack=["Python"])
    result = await ComparativeAgent().evaluate(
        db_session, hackathon_id=hackathon.id, submission_id=uuid.uuid4(),
        final_score=70.0, criterion_scores={}, tech_stack=["Python"],
    )
    assert result.total_submissions_in_pool == 2
    assert result.sufficient_data is True


async def test_sufficient_data_true_at_three(db_session: AsyncSession, hackathon: Hackathon) -> None:
    await _add_completed_submission(db_session, hackathon, final_score=50.0, tech_stack=["Python"])
    await _add_completed_submission(db_session, hackathon, final_score=60.0, tech_stack=["Python", "React"])
    result = await ComparativeAgent().evaluate(
        db_session, hackathon_id=hackathon.id, submission_id=uuid.uuid4(),
        final_score=70.0, criterion_scores={}, tech_stack=["Python"],
    )
    assert result.total_submissions_in_pool == 3
    assert result.sufficient_data is True
    assert result.rank_in_pool == 1  # 70 beats both peers
    assert result.pool_average_score == 55.0  # mean of the two peers (self excluded from the pool average)


async def test_tech_stack_shared_and_unique(db_session: AsyncSession, hackathon: Hackathon) -> None:
    await _add_completed_submission(db_session, hackathon, final_score=40.0, tech_stack=["Python", "React"])
    result = await ComparativeAgent().evaluate(
        db_session, hackathon_id=hackathon.id, submission_id=uuid.uuid4(),
        final_score=70.0, criterion_scores={}, tech_stack=["Python", "Rust"],
    )
    shared = {e.tech: e.count for e in result.shared_tech_stacks}
    unique = {e.tech for e in result.unique_tech_stacks}
    assert shared == {"Python": 1}
    assert unique == {"Rust"}


async def test_never_crashes_with_empty_criterion_scores(db_session: AsyncSession, hackathon: Hackathon) -> None:
    """`criterion_scores={}` (e.g. a fully-abstained evaluation) still returns cleanly."""
    result = await ComparativeAgent().evaluate(
        db_session, hackathon_id=hackathon.id, submission_id=uuid.uuid4(),
        final_score=42.0, criterion_scores={}, tech_stack=[],
    )
    assert result.criterion_comparisons == []


async def _seed_stale_report(db_session: AsyncSession, submission_id: uuid.UUID, *, stale_pool_size: int) -> Evaluation:
    """Simulates a `comparative` snapshot frozen from when this submission's own pipeline ran."""
    evaluation = (
        await db_session.execute(select(Evaluation).where(Evaluation.submission_id == submission_id))
    ).scalar_one()
    evaluation.report = {"comparative": {"total_submissions_in_pool": stale_pool_size, "rank_in_pool": 1}}
    await db_session.flush()
    return evaluation


async def test_recompute_pool_refreshes_a_stale_snapshot(db_session: AsyncSession, hackathon: Hackathon) -> None:
    """Submission A's own run only ever saw itself; a later peer completing should update A's stored snapshot."""
    first = await _add_completed_submission(db_session, hackathon, final_score=70.0, tech_stack=["Python"])
    first_evaluation = await _seed_stale_report(db_session, first.id, stale_pool_size=1)

    second = await _add_completed_submission(db_session, hackathon, final_score=50.0, tech_stack=["Python"])
    await _seed_stale_report(db_session, second.id, stale_pool_size=1)

    updated = await recompute_pool(db_session, hackathon.id)
    assert updated == 2

    comparative = first_evaluation.report["comparative"]
    assert comparative["total_submissions_in_pool"] == 2  # was frozen at 1
    assert comparative["rank_in_pool"] == 1  # 70 still beats the 50-point peer
    assert comparative["sufficient_data"] is True


async def test_recompute_pool_skips_evaluations_without_a_report(db_session: AsyncSession, hackathon: Hackathon) -> None:
    """A completed submission whose report was never written (e.g. `comparative_node` failed) is skipped, not crashed on."""
    await _add_completed_submission(db_session, hackathon, final_score=70.0, tech_stack=["Python"])
    updated = await recompute_pool(db_session, hackathon.id)
    assert updated == 0
