"""`/rankings` — the finalization-gated leaderboard — and `/hackathons/{id}/finalize`.

Finalization lives on `rankings`, not `hackathons` (`02-ARCHITECTURE.md` §5.1):
`finalized`/`finalized_at`/`finalized_by` are columns on every ranking row,
set together in one transaction. `hackathons.status = finalized` is the
coarse state alongside it.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import HackathonNotReadyToFinalizeError, NotFoundError, PermissionDeniedError
from app.database import get_session
from app.dependencies import get_current_user, require_hackathon_owner
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.ranking import Ranking
from app.models.submission import Submission
from app.models.user import User
from app.schemas.ranking import RankingResponse
from app.scoring.normalizer import rank_pool

router = APIRouter(prefix="/rankings", tags=["rankings"])
finalize_router = APIRouter(prefix="/hackathons", tags=["rankings"])

_UNSETTLED_STATUSES = {
    SubmissionStatus.PENDING, SubmissionStatus.CLONING, SubmissionStatus.ANALYZING, SubmissionStatus.EVALUATING,
}


async def _get_hackathon_or_404(session: AsyncSession, hackathon_id: uuid.UUID) -> Hackathon:
    hackathon = await session.get(Hackathon, hackathon_id)
    if hackathon is None:
        raise NotFoundError("Hackathon not found.")
    return hackathon


def _is_owner_or_admin(hackathon: Hackathon, user: User) -> bool:
    return user.role == UserRole.ADMIN or hackathon.admin_id == user.id


async def _fetch_rankings(session: AsyncSession, hackathon_id: uuid.UUID) -> list[Ranking]:
    result = await session.execute(
        select(Ranking)
        .where(Ranking.hackathon_id == hackathon_id)
        .options(selectinload(Ranking.submission).selectinload(Submission.user))
        .order_by(Ranking.rank.asc())
    )
    return list(result.scalars().all())


def _to_response(ranking: Ranking) -> RankingResponse:
    submission = ranking.submission
    user = submission.user if submission else None
    return RankingResponse(
        id=ranking.id, hackathon_id=ranking.hackathon_id, submission_id=ranking.submission_id,
        repo_name=submission.repo_name if submission else None,
        participant_name=(user.full_name or user.email) if user else None,
        rank=ranking.rank, percentile=float(ranking.percentile) if ranking.percentile is not None else None,
        normalized_score=float(ranking.normalized_score) if ranking.normalized_score is not None else None,
        finalized=ranking.finalized, finalized_at=ranking.finalized_at,
        computation_metadata=ranking.computation_metadata,
    )


def _require_rankings_visible(hackathon: Hackathon, current_user: User, rankings: list[Ranking]) -> None:
    """Participants get 403 until the organizer finalizes (or opts into early visibility)."""
    if _is_owner_or_admin(hackathon, current_user):
        return
    show_before = bool((hackathon.settings or {}).get("show_rankings_before_finalization", False))
    finalized = bool(rankings) and all(r.finalized for r in rankings)
    if not show_before and not finalized:
        raise PermissionDeniedError("Rankings aren't public until the organizer finalizes them.")


@router.get("/{hackathon_id}", response_model=list[RankingResponse])
async def get_rankings(
    hackathon_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[RankingResponse]:
    """The full leaderboard, ordered by rank."""
    hackathon = await _get_hackathon_or_404(session, hackathon_id)
    rankings = await _fetch_rankings(session, hackathon_id)
    _require_rankings_visible(hackathon, current_user, rankings)
    return [_to_response(r) for r in rankings]


@router.get("/{hackathon_id}/me", response_model=RankingResponse)
async def get_my_ranking(
    hackathon_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RankingResponse:
    """The caller's own ranking row, gated the same as the full leaderboard."""
    hackathon = await _get_hackathon_or_404(session, hackathon_id)
    rankings = await _fetch_rankings(session, hackathon_id)
    _require_rankings_visible(hackathon, current_user, rankings)
    mine = next((r for r in rankings if r.submission and r.submission.user_id == current_user.id), None)
    if mine is None:
        raise NotFoundError("You don't have a ranked submission in this hackathon.")
    return _to_response(mine)


@finalize_router.post("/{hackathon_id}/finalize", response_model=list[RankingResponse])
async def finalize_hackathon(
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[RankingResponse]:
    """Finalize rankings — only once every submission has settled (completed or failed).

    Recomputes ranks synchronously (rather than trusting the last async
    `recompute_rankings` run) so finalization is never blocked on job timing,
    then stamps every ranking row `finalized` in the same transaction.
    """
    if hackathon.status not in (HackathonStatus.ACTIVE, HackathonStatus.EVALUATING):
        raise HackathonNotReadyToFinalizeError("This hackathon has already been finalized.")

    unsettled = await session.scalar(
        select(func.count()).select_from(Submission).where(
            Submission.hackathon_id == hackathon.id, Submission.status.in_(_UNSETTLED_STATUSES)
        )
    )
    if unsettled:
        raise HackathonNotReadyToFinalizeError(f"{unsettled} submission(s) are still being evaluated.")

    rows = (
        await session.execute(
            select(Submission.id, Evaluation.final_score)
            .join(Evaluation, Evaluation.submission_id == Submission.id)
            .where(Submission.hackathon_id == hackathon.id, Submission.status == SubmissionStatus.COMPLETED)
        )
    ).all()
    scores = {str(row.id): float(row.final_score) for row in rows if row.final_score is not None}
    ranked = rank_pool(scores)

    existing = await _fetch_rankings(session, hackathon.id)
    existing_by_submission = {str(r.submission_id): r for r in existing}
    now = datetime.now(timezone.utc)

    for sub_id, (rank, percentile) in ranked.items():
        ranking = existing_by_submission.get(sub_id)
        metadata = {
            "pool_size": len(scores),
            "tie_handling": "standard competition ranking — ties share the best rank",
            "score_used": "final_score (weighted sum over criteria, per aggregate_evaluation)",
        }
        if ranking is None:
            ranking = Ranking(
                hackathon_id=hackathon.id, submission_id=uuid.UUID(sub_id),
                rank=rank, percentile=percentile, normalized_score=scores[sub_id], computation_metadata=metadata,
            )
            session.add(ranking)
        else:
            ranking.rank = rank
            ranking.percentile = percentile
            ranking.normalized_score = scores[sub_id]
            ranking.computation_metadata = metadata
        ranking.finalized = True
        ranking.finalized_at = now
        ranking.finalized_by = current_user.id

    hackathon.status = HackathonStatus.FINALIZED
    await session.commit()

    final_rankings = await _fetch_rankings(session, hackathon.id)
    return [_to_response(r) for r in final_rankings]
