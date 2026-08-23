"""`/submissions` — create, fetch, and delete a participant's repository submission.

Stage 0 (validation) runs synchronously here, before any clone: hackathon
must be active, the caller must have joined, and the caller must not already
have a non-failed submission for this hackathon. The GitHub URL is checked
last (regex + an unauthenticated existence call) since it's the only
network-bound step — cheaper checks fail fast first. All cloning/processing
is queued onto `ingest_repository` so this handler returns quickly.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.exceptions import (
    AlreadySubmittedError,
    HackathonNotActiveError,
    NotFoundError,
    NotJoinedError,
    PermissionDeniedError,
    SubmissionNotDeletableError,
)
from app.database import get_session
from app.dependencies import get_current_user
from app.jobs.queue import enqueue_ingest_repository
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.models.hackathon import Hackathon
from app.models.hackathon_participant import HackathonParticipant
from app.models.submission import Submission
from app.models.user import User
from app.pipeline.ingestion import cleanup_clone, validate_repository_url
from app.schemas.submission import SubmissionCategoryUpdate, SubmissionCreate, SubmissionResponse

router = APIRouter(prefix="/submissions", tags=["submissions"])

_NON_DELETABLE_STATUSES = {SubmissionStatus.EVALUATING, SubmissionStatus.COMPLETED}


async def _get_submission_or_404(session: AsyncSession, submission_id: uuid.UUID) -> Submission:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise NotFoundError("Submission not found.")
    return submission


async def _require_submission_access(
    submission_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Submission:
    """The submitter, the owning hackathon's organizer, or a global admin."""
    submission = await _get_submission_or_404(session, submission_id)
    if submission.user_id == current_user.id or current_user.role == UserRole.ADMIN:
        return submission
    hackathon = await session.get(Hackathon, submission.hackathon_id)
    if hackathon is not None and hackathon.admin_id == current_user.id:
        return submission
    raise PermissionDeniedError("You don't have access to this submission.")


async def _require_organizer_access(
    submission_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Submission:
    """The owning hackathon's organizer or a global admin — never the submitter themselves."""
    submission = await _get_submission_or_404(session, submission_id)
    if current_user.role == UserRole.ADMIN:
        return submission
    hackathon = await session.get(Hackathon, submission.hackathon_id)
    if hackathon is not None and hackathon.admin_id == current_user.id:
        return submission
    raise PermissionDeniedError("You don't have permission to do that.")


async def _latest_submission(session: AsyncSession, hackathon_id: uuid.UUID, user_id: uuid.UUID) -> Submission | None:
    result = await session.execute(
        select(Submission)
        .where(Submission.hackathon_id == hackathon_id, Submission.user_id == user_id)
        .order_by(Submission.attempt.desc())
    )
    return result.scalars().first()


@router.post("", response_model=SubmissionResponse, status_code=201)
async def create_submission(
    payload: SubmissionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SubmissionResponse:
    """Validate, record, and queue a repository for evaluation. Returns immediately."""
    hackathon = await session.get(Hackathon, payload.hackathon_id)
    if hackathon is None:
        raise NotFoundError("Hackathon not found.")
    if hackathon.status != HackathonStatus.ACTIVE:
        raise HackathonNotActiveError()

    joined = await session.execute(
        select(HackathonParticipant).where(
            HackathonParticipant.hackathon_id == hackathon.id,
            HackathonParticipant.user_id == current_user.id,
        )
    )
    if joined.scalar_one_or_none() is None:
        raise NotJoinedError()

    latest = await _latest_submission(session, hackathon.id, current_user.id)
    if latest is not None and latest.status != SubmissionStatus.FAILED:
        raise AlreadySubmittedError()

    repo_metadata = await validate_repository_url(payload.repo_url, settings=settings)

    submission = Submission(
        hackathon_id=hackathon.id,
        user_id=current_user.id,
        repo_url=payload.repo_url,
        repo_name=repo_metadata.get("full_name"),
        repo_description=repo_metadata.get("description"),
        team_name=payload.team_name.strip(),
        attempt=(latest.attempt + 1) if latest else 1,
    )
    session.add(submission)
    await session.commit()
    await session.refresh(submission)

    await enqueue_ingest_repository(str(submission.id))
    return SubmissionResponse.model_validate(submission)


@router.get("/{submission_id}", response_model=SubmissionResponse)
async def get_submission(
    submission: Annotated[Submission, Depends(_require_submission_access)],
) -> SubmissionResponse:
    """Fetch one submission."""
    return SubmissionResponse.model_validate(submission)


@router.patch("/{submission_id}/category", response_model=SubmissionResponse)
async def update_submission_category(
    payload: SubmissionCategoryUpdate,
    submission: Annotated[Submission, Depends(_require_organizer_access)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SubmissionResponse:
    """Override the auto-derived category. Hackathon owner or admin only."""
    submission.category = payload.category
    await session.commit()
    await session.refresh(submission)
    return SubmissionResponse.model_validate(submission)


@router.delete("/{submission_id}", status_code=204, response_model=None)
async def delete_submission(
    submission_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Delete a submission before it reaches evaluation. Owner only."""
    submission = await _get_submission_or_404(session, submission_id)
    if submission.user_id != current_user.id:
        raise PermissionDeniedError("Only the submitter can delete this submission.")
    if submission.status in _NON_DELETABLE_STATUSES:
        raise SubmissionNotDeletableError()

    submission_id_for_cleanup = submission.id
    await session.delete(submission)
    await session.commit()
    cleanup_clone(submission_id_for_cleanup, settings=settings)
