"""`/evaluations` — the full report, per-agent detail, and admin retry."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidStatusTransitionError, NotFoundError, PermissionDeniedError
from app.database import get_session
from app.dependencies import get_current_user, require_admin
from app.jobs.queue import enqueue_ingest_repository
from app.models.enums import SubmissionStatus, UserRole
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.models.user import User
from app.schemas.evaluation import AgentResultResponse, EvaluationResponse

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


async def _require_evaluation_access(
    submission_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Evaluation:
    """The submitter, the owning hackathon's organizer, or a global admin."""
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise NotFoundError("Submission not found.")
    if submission.user_id != current_user.id and current_user.role != UserRole.ADMIN:
        hackathon = await session.get(Hackathon, submission.hackathon_id)
        if hackathon is None or hackathon.admin_id != current_user.id:
            raise PermissionDeniedError("You don't have access to this evaluation.")
    evaluation = await session.scalar(select(Evaluation).where(Evaluation.submission_id == submission_id))
    if evaluation is None:
        raise NotFoundError("This submission has not been evaluated yet.")
    return evaluation


@router.get("/{submission_id}", response_model=EvaluationResponse)
async def get_evaluation(
    evaluation: Annotated[Evaluation, Depends(_require_evaluation_access)],
) -> EvaluationResponse:
    """The full evaluation report."""
    return EvaluationResponse.model_validate(evaluation)


@router.get("/{submission_id}/agents", response_model=list[AgentResultResponse])
async def get_evaluation_agents(
    evaluation: Annotated[Evaluation, Depends(_require_evaluation_access)],
) -> list[AgentResultResponse]:
    """Per-agent detail rows, mirroring `agent_results`."""
    return [AgentResultResponse.model_validate(row) for row in evaluation.agent_results]


@router.post("/{submission_id}/retry", status_code=202)
async def retry_evaluation(
    submission_id: uuid.UUID,
    _current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    """Re-queue a failed submission from scratch (re-clone, re-analyze, re-evaluate). Admin only.

    Restarts from `pending` rather than resuming mid-pipeline: `cleanup_node`
    already removed the clone directory by the time a submission reaches
    `failed`, so there's nothing on disk to resume from.
    """
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise NotFoundError("Submission not found.")
    if submission.status != SubmissionStatus.FAILED:
        raise InvalidStatusTransitionError("Only a failed submission can be retried.")

    submission.attempt += 1
    submission.status = SubmissionStatus.PENDING
    submission.error_message = None
    submission.degraded = False
    submission.degraded_reason = None
    await session.commit()

    await enqueue_ingest_repository(str(submission.id))
    return {"detail": "Retry queued.", "submission_id": str(submission.id)}
