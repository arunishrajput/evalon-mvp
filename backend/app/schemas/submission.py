"""Pydantic v2 schemas for `submissions`: the create payload and the full response."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProjectCategory, SubmissionStatus


class SubmissionCreate(BaseModel):
    """Payload to submit a repository to a hackathon."""

    hackathon_id: uuid.UUID
    repo_url: str = Field(min_length=1, max_length=500)
    team_name: str = Field(min_length=1, max_length=100)


class SubmissionCategoryUpdate(BaseModel):
    """Admin/organizer override of an auto-derived category."""

    category: ProjectCategory


class SubmissionResponse(BaseModel):
    """A submission as returned to its owner, the hackathon owner, or an admin."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hackathon_id: uuid.UUID
    user_id: uuid.UUID
    repo_url: str
    repo_name: str | None
    repo_description: str | None
    team_name: str | None
    tech_stack: list[str]
    category: ProjectCategory | None
    status: SubmissionStatus
    error_message: str | None
    degraded: bool
    degraded_reason: str | None
    attempt: int
    submitted_at: datetime
    clone_completed_at: datetime | None
    analysis_completed_at: datetime | None
    evaluation_completed_at: datetime | None
