"""Pydantic v2 schema for the admin live dashboard payload, per `07-SPEC-ORIGINAL.md` §6."""

from __future__ import annotations

from pydantic import BaseModel


class Top5PreviewEntry(BaseModel):
    """One row of the dashboard's top-5 leaderboard preview."""

    submission_id: str
    repo_name: str | None
    team_name: str | None
    participant_name: str
    final_score: float
    rank: int


class DashboardResponse(BaseModel):
    """`hackathon_stats`, as returned to the admin dashboard and its SSE stream."""

    total_submissions: int
    evaluations_completed: int
    evaluations_in_progress: int
    evaluations_queued: int
    evaluations_failed: int
    score_distribution: dict[str, int]
    tech_stack_frequency: dict[str, int]
    avg_score: float
    top5_preview: list[Top5PreviewEntry]
