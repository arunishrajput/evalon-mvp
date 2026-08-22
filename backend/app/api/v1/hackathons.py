"""`/hackathons` and `/admin/hackathons` — CRUD, status, criteria, participants."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AlreadyJoinedError, InvalidCriteriaWeightsError, InvalidStatusTransitionError, NotFoundError
from app.database import get_session
from app.dependencies import get_current_user, require_admin, require_hackathon_owner
from app.models.criterion import Criterion
from app.models.enums import HackathonStatus
from app.models.hackathon import Hackathon
from app.models.hackathon_participant import HackathonParticipant
from app.models.submission import Submission
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.criterion import CriteriaBulkReplace, CriterionCreate, CriterionResponse
from app.schemas.hackathon import (
    AdminHackathonResponse,
    HackathonCreate,
    HackathonMeResponse,
    HackathonResponse,
    HackathonStatusUpdate,
    HackathonUpdate,
)
from app.schemas.participant import ParticipantResponse
from app.schemas.submission import SubmissionResponse

router = APIRouter(prefix="/hackathons", tags=["hackathons"])
admin_router = APIRouter(prefix="/admin", tags=["admin"])

_ALLOWED_STATUS_TRANSITIONS: dict[HackathonStatus, set[HackathonStatus]] = {
    HackathonStatus.DRAFT: {HackathonStatus.ACTIVE},
    HackathonStatus.ACTIVE: {HackathonStatus.EVALUATING},
    HackathonStatus.EVALUATING: {HackathonStatus.FINALIZED},
    HackathonStatus.FINALIZED: set(),
}


async def _get_hackathon_or_404(session: AsyncSession, hackathon_id: uuid.UUID) -> Hackathon:
    hackathon = await session.get(Hackathon, hackathon_id)
    if hackathon is None:
        raise NotFoundError("Hackathon not found.")
    return hackathon


@router.get("", response_model=PaginatedResponse[HackathonResponse])
async def list_hackathons(
    _current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[HackathonResponse]:
    """List hackathons, newest first."""
    total = await session.scalar(select(func.count()).select_from(Hackathon))
    result = await session.execute(
        select(Hackathon).order_by(Hackathon.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    items = [HackathonResponse.model_validate(h) for h in result.scalars().all()]
    return PaginatedResponse(items=items, total=total or 0, page=page, page_size=page_size)


@router.post("", response_model=HackathonResponse, status_code=201)
async def create_hackathon(
    payload: HackathonCreate,
    current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HackathonResponse:
    """Create a hackathon owned by the authenticated admin."""
    hackathon = Hackathon(
        title=payload.title,
        description=payload.description,
        admin_id=current_user.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        max_submissions=payload.max_submissions,
        settings=payload.settings.model_dump(),
    )
    session.add(hackathon)
    await session.commit()
    await session.refresh(hackathon)
    return HackathonResponse.model_validate(hackathon)


@router.get("/{hackathon_id}", response_model=HackathonResponse)
async def get_hackathon(
    hackathon_id: uuid.UUID,
    _current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HackathonResponse:
    """Fetch one hackathon with its criteria."""
    hackathon = await _get_hackathon_or_404(session, hackathon_id)
    return HackathonResponse.model_validate(hackathon)


@router.patch("/{hackathon_id}", response_model=HackathonResponse)
async def update_hackathon(
    payload: HackathonUpdate,
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HackathonResponse:
    """Partially update a hackathon. Status changes go through `/status` instead."""
    updates = payload.model_dump(exclude_unset=True, exclude={"settings"})
    for field, value in updates.items():
        setattr(hackathon, field, value)
    if payload.settings is not None:
        hackathon.settings = payload.settings.model_dump()
    await session.commit()
    await session.refresh(hackathon)
    return HackathonResponse.model_validate(hackathon)


@router.delete("/{hackathon_id}", status_code=204, response_model=None)
async def delete_hackathon(
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    """Delete a hackathon and everything under it (cascades at the DB level)."""
    await session.delete(hackathon)
    await session.commit()


@router.patch("/{hackathon_id}/status", response_model=HackathonResponse)
async def update_hackathon_status(
    payload: HackathonStatusUpdate,
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HackathonResponse:
    """Advance a hackathon's status. No skips, no reversals."""
    allowed = _ALLOWED_STATUS_TRANSITIONS[hackathon.status]
    if payload.status not in allowed:
        raise InvalidStatusTransitionError(
            f"Cannot transition from '{hackathon.status.value}' to '{payload.status.value}'."
        )
    hackathon.status = payload.status
    await session.commit()
    await session.refresh(hackathon)
    return HackathonResponse.model_validate(hackathon)


@router.get("/{hackathon_id}/criteria", response_model=list[CriterionResponse])
async def list_criteria(
    hackathon_id: uuid.UUID,
    _current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CriterionResponse]:
    """List a hackathon's criteria in display order."""
    await _get_hackathon_or_404(session, hackathon_id)
    result = await session.execute(
        select(Criterion).where(Criterion.hackathon_id == hackathon_id).order_by(Criterion.display_order)
    )
    return [CriterionResponse.model_validate(c) for c in result.scalars().all()]


@router.post("/{hackathon_id}/criteria", response_model=CriterionResponse, status_code=201)
async def add_criterion(
    payload: CriterionCreate,
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CriterionResponse:
    """Add one criterion. The full set's weights are validated on bulk replace, not here."""
    criterion = Criterion(hackathon_id=hackathon.id, **payload.model_dump())
    session.add(criterion)
    await session.commit()
    await session.refresh(criterion)
    return CriterionResponse.model_validate(criterion)


@router.put("/{hackathon_id}/criteria", response_model=list[CriterionResponse])
async def replace_criteria(
    payload: CriteriaBulkReplace,
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[CriterionResponse]:
    """Atomically replace a hackathon's entire criteria set. Weights must sum to 1.0 ± 0.001."""
    total_weight = sum(c.weight for c in payload.criteria)
    if abs(total_weight - 1.0) > 0.001:
        raise InvalidCriteriaWeightsError(f"Criteria weights must sum to 1.0 — got {total_weight:.3f}.")

    await session.execute(delete(Criterion).where(Criterion.hackathon_id == hackathon.id))
    new_criteria = [
        Criterion(hackathon_id=hackathon.id, **{**c.model_dump(), "display_order": c.display_order or index})
        for index, c in enumerate(payload.criteria)
    ]
    session.add_all(new_criteria)
    await session.commit()
    for criterion in new_criteria:
        await session.refresh(criterion)
    return [CriterionResponse.model_validate(c) for c in new_criteria]


@router.post("/{hackathon_id}/join", response_model=ParticipantResponse, status_code=201)
async def join_hackathon(
    hackathon_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ParticipantResponse:
    """Join a hackathon as the authenticated user."""
    await _get_hackathon_or_404(session, hackathon_id)
    existing = await session.execute(
        select(HackathonParticipant).where(
            HackathonParticipant.hackathon_id == hackathon_id,
            HackathonParticipant.user_id == current_user.id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise AlreadyJoinedError()

    participant = HackathonParticipant(hackathon_id=hackathon_id, user_id=current_user.id)
    session.add(participant)
    await session.commit()
    await session.refresh(participant, attribute_names=["user"])
    return ParticipantResponse.model_validate(participant)


@router.get("/{hackathon_id}/me", response_model=HackathonMeResponse)
async def get_my_hackathon_status(
    hackathon_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HackathonMeResponse:
    """The authenticated user's own join/submission state for this hackathon."""
    await _get_hackathon_or_404(session, hackathon_id)
    joined = (
        await session.execute(
            select(HackathonParticipant).where(
                HackathonParticipant.hackathon_id == hackathon_id,
                HackathonParticipant.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none() is not None

    latest_submission = (
        await session.execute(
            select(Submission)
            .where(Submission.hackathon_id == hackathon_id, Submission.user_id == current_user.id)
            .order_by(Submission.attempt.desc())
        )
    ).scalars().first()

    return HackathonMeResponse(
        joined=joined,
        submission_id=latest_submission.id if latest_submission else None,
        submission_status=latest_submission.status if latest_submission else None,
    )


@router.get("/{hackathon_id}/participants", response_model=PaginatedResponse[ParticipantResponse])
async def list_participants(
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[ParticipantResponse]:
    """List a hackathon's participants. Owner or admin only."""
    total = await session.scalar(
        select(func.count()).select_from(HackathonParticipant).where(HackathonParticipant.hackathon_id == hackathon.id)
    )
    result = await session.execute(
        select(HackathonParticipant)
        .where(HackathonParticipant.hackathon_id == hackathon.id)
        .options(selectinload(HackathonParticipant.user))
        .order_by(HackathonParticipant.joined_at)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [ParticipantResponse.model_validate(p) for p in result.scalars().all()]
    return PaginatedResponse(items=items, total=total or 0, page=page, page_size=page_size)


@router.get("/{hackathon_id}/submissions", response_model=PaginatedResponse[SubmissionResponse])
async def list_submissions(
    hackathon: Annotated[Hackathon, Depends(require_hackathon_owner)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[SubmissionResponse]:
    """List a hackathon's submissions. Owner or admin only."""
    total = await session.scalar(
        select(func.count()).select_from(Submission).where(Submission.hackathon_id == hackathon.id)
    )
    result = await session.execute(
        select(Submission)
        .where(Submission.hackathon_id == hackathon.id)
        .order_by(Submission.submitted_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [SubmissionResponse.model_validate(s) for s in result.scalars().all()]
    return PaginatedResponse(items=items, total=total or 0, page=page, page_size=page_size)


@admin_router.get("/hackathons", response_model=PaginatedResponse[AdminHackathonResponse])
async def list_all_hackathons_with_stats(
    _current_user: Annotated[User, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedResponse[AdminHackathonResponse]:
    """List every hackathon with participant/submission counts, for the admin overview."""
    total = await session.scalar(select(func.count()).select_from(Hackathon))
    result = await session.execute(
        select(Hackathon).order_by(Hackathon.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    hackathons = result.scalars().all()

    items = []
    for hackathon in hackathons:
        participant_count = await session.scalar(
            select(func.count()).select_from(HackathonParticipant).where(HackathonParticipant.hackathon_id == hackathon.id)
        )
        submission_count = await session.scalar(
            select(func.count()).select_from(Submission).where(Submission.hackathon_id == hackathon.id)
        )
        base = HackathonResponse.model_validate(hackathon).model_dump()
        items.append(
            AdminHackathonResponse(
                **base, participant_count=participant_count or 0, submission_count=submission_count or 0
            )
        )
    return PaginatedResponse(items=items, total=total or 0, page=page, page_size=page_size)
