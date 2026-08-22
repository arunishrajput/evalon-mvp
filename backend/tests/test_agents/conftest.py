"""Shared fixtures and factories for Phase 8's agent/orchestration tests."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.criterion import Criterion
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.models.user import User
from app.pipeline.analyzers.complexity import ComplexityReport, DocstringReport
from app.pipeline.analyzers.heuristics import HeuristicReport
from app.pipeline.analyzers.secrets import SecretsReport
from app.pipeline.analyzers.semgrep_runner import SemgrepReport
from app.pipeline.analyzers.structure import StructureReport
from app.pipeline.context_builder import RepoContext
from app.pipeline.static_analysis import StaticAnalysisReport

_CRITERIA = [
    ("Code Quality", Decimal("0.400"), "code_quality"),
    ("Innovation", Decimal("0.350"), "innovation"),
    ("Technical Understanding", Decimal("0.250"), "repo_understanding"),
]


def make_static_analysis_report(**overrides) -> StaticAnalysisReport:
    """A complete, valid `StaticAnalysisReport` with reasonable defaults, for fallback-scoring tests."""
    defaults = {
        "complexity": ComplexityReport(
            functions_analyzed=10, over_threshold_count=1, evidence="1 of 10 functions over threshold."
        ),
        "docstrings": DocstringReport(
            definitions_total=10, definitions_documented=7, docstring_ratio=0.7, evidence="7 of 10 documented."
        ),
        "heuristics": HeuristicReport(
            files_analyzed=5, avg_file_length=120.0, try_block_count=4, risky_call_site_count=5, evidence="ok"
        ),
        "structure": StructureReport(
            has_tests_dir=True, has_ci_config=True, has_dockerfile=False, has_env_example=False,
            has_gitignore=True, has_license=True, readme_score=80, evidence="ok",
        ),
        "secrets": SecretsReport(findings_count=0, findings=[], evidence="No secrets found."),
        "semgrep": SemgrepReport(enabled=False, findings_count=0, findings=[], evidence="Semgrep disabled."),
    }
    defaults.update(overrides)
    return StaticAnalysisReport(**defaults)


def make_repo_context(**overrides) -> RepoContext:
    """A complete, valid `RepoContext` with reasonable defaults."""
    defaults = {
        "file_tree_summary": {"total_files": 5, "total_size_bytes": 1000, "top_level_dirs": ["src"]},
        "language_breakdown": {"Python": {"files": 5, "lines": 500}},
        "dependencies": ["requests"],
        "tech_stack": ["Python"],
        "project_type": "python",
        "readme_content": "# Demo\nA demo project.",
        "static_analysis": make_static_analysis_report(),
        "code_samples": [],
    }
    defaults.update(overrides)
    return RepoContext(**defaults)


@pytest.fixture
async def hackathon(db_session: AsyncSession) -> Hackathon:
    """An active hackathon with the standard 3 criteria, each mapped to one agent."""
    admin = User(email=f"admin-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.ADMIN)
    db_session.add(admin)
    await db_session.flush()

    hackathon = Hackathon(title="Test Hackathon", admin_id=admin.id, status=HackathonStatus.ACTIVE)
    db_session.add(hackathon)
    await db_session.flush()

    for name, weight, agent_id in _CRITERIA:
        db_session.add(Criterion(hackathon_id=hackathon.id, name=name, weight=weight, agent_id=agent_id))
    await db_session.flush()
    await db_session.refresh(hackathon, attribute_names=["criteria"])
    return hackathon


@pytest.fixture
async def submission(db_session: AsyncSession, hackathon: Hackathon) -> Submission:
    """A submission already at `analyzing`, as `run_evaluation` expects to find it."""
    user = User(email=f"user-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add(user)
    await db_session.flush()

    submission = Submission(
        hackathon_id=hackathon.id, user_id=user.id, repo_url="https://github.com/example/demo",
        status=SubmissionStatus.ANALYZING,
    )
    db_session.add(submission)
    await db_session.flush()
    return submission
