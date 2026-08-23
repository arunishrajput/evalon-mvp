"""Pydantic v2 schema for `rankings`. Built manually in the router (not `from_attributes`
straight off the ORM row) since `repo_name`/`participant_name` come from joined tables.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class RankingResponse(BaseModel):
    """One submission's computed rank within its hackathon."""

    id: uuid.UUID
    hackathon_id: uuid.UUID
    submission_id: uuid.UUID
    repo_name: str | None
    team_name: str | None
    participant_name: str | None
    rank: int
    percentile: float | None
    normalized_score: float | None
    computed_rank: int
    computed_percentile: float | None
    manual_override: bool
    overridden_at: datetime | None
    finalized: bool
    finalized_at: datetime | None
    computation_metadata: dict | None


class RankingReorderRequest(BaseModel):
    """The full desired rank order: submission ids from 1st place to last."""

    submission_ids: list[uuid.UUID]
