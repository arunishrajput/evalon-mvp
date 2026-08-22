"""Pydantic v2 schema for `submissions`. Read-only listing for Phase 4;
the create/ingest flow belongs to Phase 6.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import SubmissionStatus


class SubmissionResponse(BaseModel):
    """A submission as returned to hackathon owners/admins."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hackathon_id: uuid.UUID
    user_id: uuid.UUID
    repo_url: str
    repo_name: str | None
    status: SubmissionStatus
    degraded: bool
    attempt: int
    submitted_at: datetime
