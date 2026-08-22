"""Pydantic v2 schemas for `evaluations` and `agent_results`."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import EvaluationStatus


class AgentResultResponse(BaseModel):
    """One agent's persisted score, evidence, and reasoning."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_id: str
    criterion_id: uuid.UUID
    score_raw: float | None
    confidence: float | None
    evidence: list[dict] | None
    top_evidence: list[str]
    strengths: list[str] | None
    weaknesses: list[str] | None
    reasoning: str | None
    abstained: bool
    abstain_reason: str | None
    fallback_used: bool
    created_at: datetime


class EvaluationResponse(BaseModel):
    """The full evaluation for one submission, including its assembled report."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    submission_id: uuid.UUID
    hackathon_id: uuid.UUID
    status: EvaluationStatus
    final_score: float | None
    report: dict | None
    agents_completed: list[str]
    agents_abstained: list[str]
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
