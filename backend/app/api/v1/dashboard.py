"""`/dashboard` — live admin stats — plus `/compare` and `/admin/queue/status`.

The dashboard SSE stream reuses `stream.py`'s generic transport
(`sse_event_stream`/`format_sse`/`SSE_HEADERS`) on the `evalon:dashboard:{id}`
channel that `jobs/tasks.py`'s `recompute_rankings`/`update_hackathon_stats`
publish to — the same buffered-replay-then-live contract as submission
progress, just a different channel and event vocabulary (`stats_update`,
`rankings_updated`).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.stream import SSE_HEADERS, format_sse, sse_event_stream
from app.core.exceptions import InvalidCredentialsError, NotFoundError, PermissionDeniedError
from app.core.security import decode_token_from_query
from app.database import async_session_factory, get_session
from app.dependencies import get_current_user, require_admin, require_hackathon_owner
from app.jobs.queue import get_arq_pool
from app.models.enums import UserRole
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.hackathon_stats import HackathonStats
from app.models.ranking import Ranking
from app.models.submission import Submission
from app.models.user import User
from app.schemas.dashboard import DashboardResponse

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
compare_router = APIRouter(prefix="/compare", tags=["compare"])
admin_router = APIRouter(prefix="/admin", tags=["admin"])

_MAX_COMPARE = 3
_EMPTY_DASHBOARD = DashboardResponse(
    total_submissions=0, evaluations_completed=0, evaluations_in_progress=0, evaluations_queued=0,
    evaluations_failed=0, score_distribution={}, tech_stack_frequency={}, avg_score=0.0, top5_preview=[],
)


def _stats_to_response(stats: HackathonStats | None) -> DashboardResponse:
    if stats is None:
        return _EMPTY_DASHBOARD
    return DashboardResponse(
        total_submissions=stats.total_submissions, evaluations_completed=stats.evaluations_completed,
        evaluations_in_progress=stats.evaluations_in_progress, evaluations_queued=stats.evaluations_queued,
        evaluations_failed=stats.evaluations_failed, score_distribution=stats.score_distribution,
        tech_stack_frequency=stats.tech_stack_frequency, avg_score=float(stats.avg_score or 0.0),
        top5_preview=stats.top5_preview,
    )


@router.get("/{hackathon_id}", response_model=DashboardResponse)
async def get_dashboard(
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DashboardResponse:
    """Live aggregate stats for one hackathon. Zeroed defaults before any evaluation completes."""
    stats = await session.scalar(select(HackathonStats).where(HackathonStats.hackathon_id == hackathon.id))
    return _stats_to_response(stats)


@router.get("/{hackathon_id}/stream")
async def dashboard_stream(hackathon_id: uuid.UUID, token: str | None = Query(default=None)) -> StreamingResponse:
    """SSE stream of `stats_update`/`rankings_updated` events. Owner or admin only."""
    channel = f"evalon:dashboard:{hackathon_id}"

    async def _generator() -> AsyncIterator[str]:
        try:
            user_id = decode_token_from_query(token)
        except InvalidCredentialsError as exc:
            yield format_sse({"event": "error", "data": {"message": exc.message, "seq": 0}})
            return
        async with async_session_factory() as session:
            user = await session.get(User, user_id)
            hackathon = await session.get(Hackathon, hackathon_id)
            authorized = (
                user is not None and hackathon is not None
                and (user.role == UserRole.ADMIN or hackathon.admin_id == user.id)
            )
        if not authorized:
            yield format_sse({"event": "error", "data": {"message": "You don't have access to this dashboard.", "seq": 0}})
            return
        async for chunk in sse_event_stream(channel):
            yield chunk

    return StreamingResponse(_generator(), media_type="text/event-stream", headers=SSE_HEADERS)


@compare_router.get("/{hackathon_id}")
async def compare_submissions(
    hackathon_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    submission_ids: str = Query(..., description="Comma-separated submission ids, max 3"),
) -> dict:
    """Side-by-side comparison of up to 3 submissions. Gated the same as rankings."""
    hackathon = await session.get(Hackathon, hackathon_id)
    if hackathon is None:
        raise NotFoundError("Hackathon not found.")

    is_owner_or_admin = current_user.role == UserRole.ADMIN or hackathon.admin_id == current_user.id
    if not is_owner_or_admin:
        show_before = bool((hackathon.settings or {}).get("show_rankings_before_finalization", False))
        any_finalized = await session.scalar(
            select(Ranking.finalized).where(Ranking.hackathon_id == hackathon_id).limit(1)
        )
        if not show_before and not any_finalized:
            raise PermissionDeniedError("Comparison isn't public until the organizer finalizes rankings.")

    ids = [s.strip() for s in submission_ids.split(",") if s.strip()][:_MAX_COMPARE]
    ranking_rows = (
        await session.execute(select(Ranking).where(Ranking.hackathon_id == hackathon_id))
    ).scalars().all()
    ranking_by_submission = {str(r.submission_id): r for r in ranking_rows}

    submissions_out = []
    for sub_id in ids:
        submission = await session.scalar(
            select(Submission).where(Submission.id == uuid.UUID(sub_id)).options(selectinload(Submission.user))
        )
        if submission is None or submission.hackathon_id != hackathon_id:
            continue
        evaluation = await session.scalar(select(Evaluation).where(Evaluation.submission_id == submission.id))
        if evaluation is None or evaluation.report is None:
            continue
        report = evaluation.report
        ranking = ranking_by_submission.get(sub_id)
        submissions_out.append({
            "submission_id": sub_id,
            "repo_name": submission.repo_name,
            "participant_name": (submission.user.full_name or submission.user.email) if submission.user else None,
            "final_score": report["scores"]["overall"],
            "scores_by_criterion": [
                {"criterion": c["criterion"], "score": c["score"], "weight": c["weight"], "top_evidence": c["top_evidence"]}
                for c in report["scores"]["by_criterion"]
            ],
            "strengths": report["strengths"],
            "weaknesses": report["weaknesses"],
            "tech_stack": report["tech_stack"],
            "rank": ranking.rank if ranking else None,
            "percentile": float(ranking.percentile) if ranking and ranking.percentile is not None else None,
        })
    return {"submissions": submissions_out}


@admin_router.get("/queue/status")
async def queue_status(_current_user: Annotated[User, Depends(require_admin)]) -> dict:
    """Live ARQ queue depth, read straight from the Redis sorted set ARQ enqueues into."""
    pool = await get_arq_pool()
    depth = await pool.zcard(pool.default_queue_name)
    return {"queue_name": pool.default_queue_name, "queue_depth": depth}
