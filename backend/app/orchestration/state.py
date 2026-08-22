"""`EvaluationState` — the data every graph node reads and writes, per `07-SPEC-ORIGINAL.md` §7."""

from __future__ import annotations

from typing import TypedDict

from app.agents.base import AgentResult
from app.pipeline.context_builder import RepoContext


class EvaluationState(TypedDict):
    """State threaded through the sequential evaluation graph for one submission."""

    submission_id: str
    hackathon_id: str
    repo_context: RepoContext
    agent_results: dict[str, AgentResult]
    errors: list[str]
    completed_agents: list[str]
    model_lock_acquired: bool
    pipeline_start_time: float
