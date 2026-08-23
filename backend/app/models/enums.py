"""Python enums backing the hand-declared Postgres enum types.

Delta D3 (02-ARCHITECTURE.md §5): Postgres enum types are created explicitly
in the first Alembic migration, never via autogenerate. `pg_enum()` binds a
SQLAlchemy column to an existing type instead of trying to create one.
"""

from enum import Enum as PyEnum
from typing import Any

from sqlalchemy import Enum as SAEnum


class UserRole(str, PyEnum):
    """`users.role`."""

    ADMIN = "admin"
    PARTICIPANT = "participant"


class HackathonStatus(str, PyEnum):
    """`hackathons.status`."""

    DRAFT = "draft"
    ACTIVE = "active"
    EVALUATING = "evaluating"
    FINALIZED = "finalized"


class SubmissionStatus(str, PyEnum):
    """`submissions.status`. No `processing`, no `degraded` — see `submissions.degraded`."""

    PENDING = "pending"
    CLONING = "cloning"
    ANALYZING = "analyzing"
    EVALUATING = "evaluating"
    COMPLETED = "completed"
    FAILED = "failed"


class ProjectCategory(str, PyEnum):
    """`submissions.category`. Best-effort, keyword-derived from dependencies at analysis time; admin-overridable."""

    AI_ML = "ai_ml"
    BLOCKCHAIN = "blockchain"
    CYBERSECURITY = "cybersecurity"
    WEB_DEV = "web_dev"
    MOBILE_DEV = "mobile_dev"
    DATA_SCIENCE = "data_science"
    DEVOPS_INFRA = "devops_infra"
    GAME_DEV = "game_dev"
    OTHER = "other"


class EvaluationStatus(str, PyEnum):
    """`evaluations.status`. This is the enum that carries `degraded`."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    DEGRADED = "degraded"


class ChatRole(str, PyEnum):
    """`chat_messages.role`."""

    USER = "user"
    ASSISTANT = "assistant"


def pg_enum(python_enum: type[PyEnum], name: str) -> SAEnum[Any]:
    """Bind a column to a Postgres enum type created by hand in Alembic.

    `create_type=False` stops SQLAlchemy from ever issuing `CREATE TYPE` —
    the migration owns that. `values_callable` stores the lowercase enum
    values (`"admin"`), not the uppercase member names (`"ADMIN"`).
    """
    return SAEnum(
        python_enum,
        name=name,
        values_callable=lambda obj: [member.value for member in obj],
        native_enum=True,
        create_type=False,
    )
