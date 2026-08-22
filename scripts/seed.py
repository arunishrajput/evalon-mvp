"""Idempotent demo data seed — safe to run twice.

Creates the admin + 3 participant accounts, one active hackathon, its three
weighted criteria, and joins the participants. Run inside the backend
container, where the app's dependencies live:

    docker compose exec backend python -m scripts.seed

Wired to `make seed`.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal
from pathlib import Path

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models import Criterion, Hackathon, HackathonParticipant, User
from app.models.enums import HackathonStatus, UserRole

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ADMIN_EMAIL = "admin@evalon.dev"
ADMIN_PASSWORD = "admin123"
PARTICIPANT_PASSWORD = "test123"
PARTICIPANT_EMAILS = [f"participant{i}@evalon.dev" for i in range(1, 4)]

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


async def seed() -> None:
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

    demo_repos = _load_demo_repo_suggestions() or [DEMO_REPO_FALLBACK]

    print("Seed complete.")
    print(f"  Admin:        {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
    print(f"  Participants: {', '.join(PARTICIPANT_EMAILS)} / {PARTICIPANT_PASSWORD}")
    print(f"  Hackathon:    {HACKATHON_TITLE} (active)")
    print("  Criteria:     Code Quality 0.40, Innovation 0.35, Project Understanding 0.25")
    print("  Suggested demo repos:")
    for repo in demo_repos:
        print(f"    - {repo}")


if __name__ == "__main__":
    asyncio.run(seed())
