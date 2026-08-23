"""`submissions`.

Status walk: `pending` -> `cloning` (ingestion) -> `analyzing` (file
processing + static analysis) -> `evaluating` (agents) -> `completed` or
`failed`. A degraded run still ends `completed`, with `degraded = true` —
`status` itself never carries `processing` or `degraded` (delta, see
02-ARCHITECTURE.md §5.1).

Delta D2: a partial unique index over non-failed rows (declared in the
Alembic migration, not here) plus the `attempt` counter let a participant
resubmit during the demo without a database reset.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Boolean, DateTime

from app.database import Base
from app.models.enums import ProjectCategory, SubmissionStatus, pg_enum

if TYPE_CHECKING:
    from app.models.chat_session import ChatSession
    from app.models.evaluation import Evaluation
    from app.models.hackathon import Hackathon
    from app.models.ranking import Ranking
    from app.models.repo_embedding import RepoEmbedding
    from app.models.user import User


class Submission(Base):
    """A participant's submitted GitHub repository for one hackathon attempt."""

    __tablename__ = "submissions"
    __table_args__ = (
        Index("ix_submissions_hackathon_status", "hackathon_id", "status"),
        Index("ix_submissions_hackathon_id", "hackathon_id"),
        Index(
            "uq_submissions_hackathon_user_active",
            "hackathon_id",
            "user_id",
            unique=True,
            postgresql_where=text("status <> 'failed'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    repo_url: Mapped[str] = mapped_column(String(500), nullable=False)
    repo_name: Mapped[str | None] = mapped_column(String(255))
    repo_description: Mapped[str | None] = mapped_column(Text)
    team_name: Mapped[str | None] = mapped_column(String(100))
    tech_stack: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    category: Mapped[ProjectCategory | None] = mapped_column(pg_enum(ProjectCategory, "project_category"))
    status: Mapped[SubmissionStatus] = mapped_column(
        pg_enum(SubmissionStatus, "submission_status"),
        server_default=SubmissionStatus.PENDING.value,
    )
    error_message: Mapped[str | None] = mapped_column(Text)
    degraded: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    degraded_reason: Mapped[str | None] = mapped_column(Text)
    attempt: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    clone_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    analysis_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evaluation_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    hackathon: Mapped["Hackathon"] = relationship(back_populates="submissions")
    user: Mapped["User"] = relationship(back_populates="submissions")
    evaluation: Mapped["Evaluation | None"] = relationship(
        back_populates="submission", uselist=False, passive_deletes="all"
    )
    ranking: Mapped["Ranking | None"] = relationship(back_populates="submission", uselist=False, passive_deletes="all")
    chat_sessions: Mapped[list["ChatSession"]] = relationship(back_populates="submission", passive_deletes="all")
    embeddings: Mapped[list["RepoEmbedding"]] = relationship(back_populates="submission", passive_deletes="all")
