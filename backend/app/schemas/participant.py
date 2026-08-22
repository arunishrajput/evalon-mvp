"""Pydantic v2 schema for `hackathon_participants`."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.user import UserResponse


class ParticipantResponse(BaseModel):
    """A hackathon join record, with the joining user nested."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hackathon_id: uuid.UUID
    user_id: uuid.UUID
    joined_at: datetime
    user: UserResponse
