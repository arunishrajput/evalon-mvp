"""Pydantic v2 schemas for `criteria`. Weights are validated for range here;
the cross-criterion "must sum to 1.0" invariant is enforced in the router,
where the full set for a hackathon is known.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CriterionCreate(BaseModel):
    """Payload to add one criterion to a hackathon."""

    name: str = Field(max_length=255)
    description: str | None = None
    weight: float = Field(ge=0, le=1)
    agent_id: str | None = Field(default=None, max_length=100)
    display_order: int = 0


class CriterionUpdate(BaseModel):
    """Partial update payload for one criterion."""

    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    weight: float | None = Field(default=None, ge=0, le=1)
    agent_id: str | None = Field(default=None, max_length=100)
    display_order: int | None = None


class CriteriaBulkReplace(BaseModel):
    """Payload to atomically replace an entire hackathon's criteria set."""

    criteria: list[CriterionCreate] = Field(min_length=1)


class CriterionResponse(BaseModel):
    """A criterion as returned to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    hackathon_id: uuid.UUID
    name: str
    description: str | None
    weight: float
    agent_id: str | None
    display_order: int
    created_at: datetime
