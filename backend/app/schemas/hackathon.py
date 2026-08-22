"""Pydantic v2 schemas for `hackathons`."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import HackathonStatus, SubmissionStatus
from app.schemas.criterion import CriterionResponse


class HackathonSettings(BaseModel):
    """`hackathons.settings`. Defaults per `02-ARCHITECTURE.md` §5.1."""

    allow_private_repos: bool = False
    max_repo_size_mb: int = 50
    evaluation_mode: str = "standard"
    show_rankings_before_finalization: bool = False


class HackathonCreate(BaseModel):
    """Payload to create a hackathon."""

    title: str = Field(max_length=255)
    description: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    max_submissions: int = Field(default=100, ge=1)
    settings: HackathonSettings = Field(default_factory=HackathonSettings)


class HackathonUpdate(BaseModel):
    """Partial update payload. Status changes go through the dedicated status endpoint."""

    title: str | None = Field(default=None, max_length=255)
    description: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    max_submissions: int | None = Field(default=None, ge=1)
    settings: HackathonSettings | None = None


class HackathonStatusUpdate(BaseModel):
    """Payload for the dedicated status-transition endpoint."""

    status: HackathonStatus


class HackathonResponse(BaseModel):
    """A hackathon as returned to clients, with its criteria nested."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    admin_id: uuid.UUID
    status: HackathonStatus
    start_date: datetime | None
    end_date: datetime | None
    max_submissions: int
    settings: dict
    created_at: datetime
    updated_at: datetime
    criteria: list[CriterionResponse] = []


class AdminHackathonResponse(HackathonResponse):
    """A hackathon with aggregate stats, for the admin overview list."""

    participant_count: int = 0
    submission_count: int = 0


class HackathonMeResponse(BaseModel):
    """The authenticated participant's own join/submission state for a hackathon.

    Lets the frontend show "already submitted" upfront instead of only after
    a failed submit attempt.
    """

    joined: bool
    submission_id: uuid.UUID | None = None
    submission_status: SubmissionStatus | None = None
