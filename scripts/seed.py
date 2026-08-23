"""Idempotent demo data seed — safe to run twice.

Creates the admin + 5 participant accounts, one active hackathon, its three
weighted criteria, and joins the participants. Run inside the backend
container, where the app's dependencies live:

    docker compose exec backend python -m scripts.seed

Wired to `make seed`.
"""

from __future__ import annotations

import argparse
import asyncio
from decimal import Decimal
from pathlib import Path

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_provider import FakeLLMProvider
from app.config import get_settings
from app.core.events import get_event_bus
from app.database import async_session_factory
from app.jobs.queue import get_arq_pool
from app.jobs.tasks import recompute_rankings
from app.models import Criterion, Hackathon, HackathonParticipant, Submission, User
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.pipeline.analyzers.complexity import ComplexityReport, DocstringReport
from app.pipeline.analyzers.heuristics import HeuristicReport
from app.pipeline.analyzers.secrets import SecretsReport
from app.pipeline.analyzers.semgrep_runner import SemgrepReport
from app.pipeline.analyzers.structure import StructureReport
from app.pipeline.context_builder import RepoContext
from app.pipeline.static_analysis import StaticAnalysisReport

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ADMIN_EMAIL = "admin@evalon.dev"
ADMIN_PASSWORD = "admin123"
PARTICIPANT_PASSWORD = "test123"
PARTICIPANT_EMAILS = [f"participant{i}@evalon.dev" for i in range(1, 6)]

HACKATHON_TITLE = "AI Hackathon 2026"

CRITERIA = [
    {"name": "Code Quality", "weight": Decimal("0.400"), "agent_id": "code_quality", "display_order": 0},
    {"name": "Innovation", "weight": Decimal("0.350"), "agent_id": "innovation", "display_order": 1},
    {
        "name": "Project Understanding",
        "weight": Decimal("0.250"),
        "agent_id": "repo_understanding",
        "display_order": 2,
    },
]

PROGRESS_MD_PATH = Path(__file__).resolve().parents[1] / "PROGRESS.md"
DEMO_REPO_FALLBACK = "(none vetted yet — populate PROGRESS.md §3 'Vetted demo repos'; must be 2-15MB, <2000 files)"


def _load_demo_repo_suggestions(progress_md_path: Path = PROGRESS_MD_PATH, limit: int = 3) -> list[str]:
    """Read up to `limit` vetted demo repo URLs out of PROGRESS.md's §3 table.

    Non-fatal if the file isn't mounted or the table is still empty — the
    operator fills this table in as a parallel track (04-BUILD-PLAN.md §E).
    """
    if not progress_md_path.exists():
        return []

    in_section = False
    urls: list[str] = []
    for line in progress_md_path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("### Vetted demo repos"):
            in_section = True
            continue
        if in_section and stripped.startswith("#"):
            break
        if not in_section or not stripped.startswith("|"):
            continue

        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        url = cells[0] if cells else ""
        if not url or url.lower() == "url" or set(url) <= {"-"}:
            continue
        urls.append(url)
        if len(urls) >= limit:
            break

    return urls


async def _get_or_create_user(
    session: AsyncSession, email: str, password: str, role: UserRole, full_name: str
) -> User:
    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is not None:
        return user
    user = User(email=email, hashed_password=pwd_context.hash(password), full_name=full_name, role=role)
    session.add(user)
    await session.flush()
    return user


async def _get_or_create_hackathon(session: AsyncSession, admin: User) -> Hackathon:
    result = await session.execute(select(Hackathon).where(Hackathon.title == HACKATHON_TITLE))
    hackathon = result.scalar_one_or_none()
    if hackathon is not None:
        return hackathon
    hackathon = Hackathon(title=HACKATHON_TITLE, admin_id=admin.id, status=HackathonStatus.ACTIVE)
    session.add(hackathon)
    await session.flush()
    return hackathon


async def _ensure_criteria(session: AsyncSession, hackathon: Hackathon) -> None:
    result = await session.execute(select(Criterion).where(Criterion.hackathon_id == hackathon.id))
    existing_names = {criterion.name for criterion in result.scalars().all()}
    for spec in CRITERIA:
        if spec["name"] in existing_names:
            continue
        session.add(Criterion(hackathon_id=hackathon.id, **spec))


async def _ensure_participant(session: AsyncSession, hackathon: Hackathon, user: User) -> None:
    result = await session.execute(
        select(HackathonParticipant).where(
            HackathonParticipant.hackathon_id == hackathon.id,
            HackathonParticipant.user_id == user.id,
        )
    )
    if result.scalar_one_or_none() is not None:
        return
    session.add(HackathonParticipant(hackathon_id=hackathon.id, user_id=user.id))


# --- --with-evaluations fixtures ------------------------------------------------------
#
# THESE ARE FIXTURES, NOT REAL EVALUATIONS. Every score below comes from
# `FakeLLMProvider` (deterministic, canned JSON — see its own docstring) so
# the frontend has real-shaped data to build against before Ollama is ever
# involved. If this data is ever on screen for judges, say so out loud.

_DEMO_SUBMISSIONS = [
    {
        "team_name": "Team Todoist",
        "repo_name": "acme-hacks/smart-todo",
        "repo_url": "https://github.com/acme-hacks/smart-todo",
        "repo_description": "AI-powered todo list with smart scheduling. (seed fixture)",
        "tech_stack": ["Python", "FastAPI"],
        "project_type": "Web Application",
        "variant": "clean",
    },
    {
        "team_name": "Relay Runners",
        "repo_name": "acme-hacks/chat-relay",
        "repo_url": "https://github.com/acme-hacks/chat-relay",
        "repo_description": "Real-time chat relay service. (seed fixture)",
        "tech_stack": ["Python", "WebSockets"],
        "project_type": "API",
        "variant": "average",
    },
    {
        "team_name": "Pipeline Pirates",
        "repo_name": "acme-hacks/data-pipeline",
        "repo_url": "https://github.com/acme-hacks/data-pipeline",
        "repo_description": "Batch ML data pipeline. (seed fixture)",
        "tech_stack": ["Python", "Pandas"],
        "project_type": "ML Project",
        "variant": "rough",
    },
]

_VARIANT_STATIC_ANALYSIS = {
    "clean": dict(
        functions_analyzed=80, over_threshold_count=2, docstring_ratio=0.85, avg_file_length=110.0,
        try_block_count=20, risky_call_site_count=22, readme_score=90,
        has_tests_dir=True, has_ci_config=True, has_dockerfile=True, has_license=True, secrets_count=0,
    ),
    "average": dict(
        functions_analyzed=60, over_threshold_count=8, docstring_ratio=0.5, avg_file_length=180.0,
        try_block_count=10, risky_call_site_count=18, readme_score=60,
        has_tests_dir=True, has_ci_config=False, has_dockerfile=False, has_license=True, secrets_count=0,
    ),
    "rough": dict(
        functions_analyzed=40, over_threshold_count=14, docstring_ratio=0.15, avg_file_length=310.0,
        try_block_count=2, risky_call_site_count=20, readme_score=30,
        has_tests_dir=False, has_ci_config=False, has_dockerfile=False, has_license=False, secrets_count=1,
    ),
}


def _make_fixture_repo_context(spec: dict) -> RepoContext:
    """A complete, valid `RepoContext` for one seeded demo submission."""
    v = _VARIANT_STATIC_ANALYSIS[spec["variant"]]
    static_analysis = StaticAnalysisReport(
        complexity=ComplexityReport(
            functions_analyzed=v["functions_analyzed"], over_threshold_count=v["over_threshold_count"],
            evidence=f"{v['over_threshold_count']} of {v['functions_analyzed']} functions over threshold.",
        ),
        docstrings=DocstringReport(
            definitions_total=v["functions_analyzed"],
            definitions_documented=round(v["functions_analyzed"] * v["docstring_ratio"]),
            docstring_ratio=v["docstring_ratio"], evidence=f"{v['docstring_ratio']:.0%} documented.",
        ),
        heuristics=HeuristicReport(
            files_analyzed=max(1, v["functions_analyzed"] // 8), avg_file_length=v["avg_file_length"],
            try_block_count=v["try_block_count"], risky_call_site_count=v["risky_call_site_count"],
            evidence=f"{v['try_block_count']} try blocks across {v['risky_call_site_count']} risky call sites.",
        ),
        structure=StructureReport(
            has_tests_dir=v["has_tests_dir"], has_ci_config=v["has_ci_config"], has_dockerfile=v["has_dockerfile"],
            has_env_example=False, has_gitignore=True, has_license=v["has_license"], readme_score=v["readme_score"],
            evidence="Fixture structure scan.",
        ),
        secrets=SecretsReport(findings_count=v["secrets_count"], findings=[], evidence="Fixture secrets scan."),
        semgrep=SemgrepReport(enabled=False, findings_count=0, findings=[], evidence="Semgrep disabled."),
    )
    return RepoContext(
        file_tree_summary={"total_files": v["functions_analyzed"] // 4, "total_size_bytes": 500_000, "top_level_dirs": ["src", "tests"]},
        language_breakdown={"Python": {"files": v["functions_analyzed"] // 4, "lines": v["functions_analyzed"] * 15}},
        dependencies=spec["tech_stack"], tech_stack=spec["tech_stack"], project_type=spec["project_type"],
        readme_content=f"# {spec['repo_name']}\n\n{spec['repo_description']}", static_analysis=static_analysis,
        code_samples=[],
    )


async def _seed_evaluations(session: AsyncSession, hackathon: Hackathon, participants: list[User]) -> None:
    """Create three fully evaluated submissions using `FakeLLMProvider`. Safe to call twice."""
    import app.orchestration.graph as graph_module
    from app.orchestration.graph import run_evaluation_pipeline

    original_get_llm_provider = graph_module.get_llm_provider
    graph_module.get_llm_provider = FakeLLMProvider
    try:
        bus = get_event_bus()
        for spec, participant in zip(_DEMO_SUBMISSIONS, participants, strict=False):
            existing = await session.scalar(
                select(Submission).where(
                    Submission.hackathon_id == hackathon.id, Submission.user_id == participant.id,
                    Submission.repo_url == spec["repo_url"],
                )
            )
            if existing is not None and existing.status == SubmissionStatus.COMPLETED:
                continue

            submission = existing or Submission(
                hackathon_id=hackathon.id, user_id=participant.id, repo_url=spec["repo_url"], attempt=1,
            )
            submission.repo_name = spec["repo_name"]
            submission.team_name = spec["team_name"]
            submission.repo_description = spec["repo_description"]
            submission.tech_stack = spec["tech_stack"]
            submission.status = SubmissionStatus.ANALYZING
            if existing is None:
                session.add(submission)
            await session.flush()

            repo_context = _make_fixture_repo_context(spec)
            channel = f"evalon:progress:{submission.id}"
            await run_evaluation_pipeline(
                session=session, bus=bus, channel=channel, submission=submission,
                hackathon=hackathon, repo_context=repo_context, settings=get_settings(),
            )
            await session.commit()
    finally:
        graph_module.get_llm_provider = original_get_llm_provider

    pool = await get_arq_pool()
    await recompute_rankings({"redis": pool}, str(hackathon.id))


async def seed(with_evaluations: bool = False) -> None:
    """Create demo data if it doesn't already exist. Safe to call repeatedly."""
    async with async_session_factory() as session:
        admin = await _get_or_create_user(session, ADMIN_EMAIL, ADMIN_PASSWORD, UserRole.ADMIN, "Evalon Admin")
        participants = [
            await _get_or_create_user(
                session, email, PARTICIPANT_PASSWORD, UserRole.PARTICIPANT, email.split("@")[0]
            )
            for email in PARTICIPANT_EMAILS
        ]
        hackathon = await _get_or_create_hackathon(session, admin)
        await _ensure_criteria(session, hackathon)
        for participant in participants:
            await _ensure_participant(session, hackathon, participant)
        await session.commit()

        if with_evaluations:
            # `_ensure_criteria` above added Criterion rows by FK only, which doesn't
            # retroactively populate an already-loaded `hackathon.criteria` collection —
            # force a fresh reload so `EvaluationPipeline` sees the real criteria set.
            await session.refresh(hackathon, attribute_names=["criteria"])
            await _seed_evaluations(session, hackathon, participants)

    demo_repos = _load_demo_repo_suggestions() or [DEMO_REPO_FALLBACK]

    print("Seed complete.")
    print(f"  Admin:        {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
    print(f"  Participants: {', '.join(PARTICIPANT_EMAILS)} / {PARTICIPANT_PASSWORD}")
    print(f"  Hackathon:    {HACKATHON_TITLE} (active)")
    print("  Criteria:     Code Quality 0.40, Innovation 0.35, Project Understanding 0.25")
    print("  Suggested demo repos:")
    for repo in demo_repos:
        print(f"    - {repo}")
    if with_evaluations:
        print("  Evaluations:  3 FIXTURE evaluations seeded via FakeLLMProvider — NOT real AI output.")
        for spec in _DEMO_SUBMISSIONS:
            print(f"    - {spec['repo_name']} ({spec['variant']})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-evaluations", action="store_true",
        help="Also seed three fully evaluated submissions using FakeLLMProvider fixtures.",
    )
    args = parser.parse_args()
    asyncio.run(seed(with_evaluations=args.with_evaluations))
