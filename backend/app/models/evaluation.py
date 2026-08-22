"""`evaluations` — one per submission. `status` is the enum that carries `degraded`."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base
from app.models.enums import EvaluationStatus, pg_enum

if TYPE_CHECKING:
    from app.models.agent_result import AgentResult
    from app.models.submission import Submission


class Evaluation(Base):
    """The aggregate scoring run for one submission."""

    __tablename__ = "evaluations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("submissions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[EvaluationStatus] = mapped_column(
        pg_enum(EvaluationStatus, "evaluation_status"),
        server_default=EvaluationStatus.PENDING.value,
    )
    final_score: Mapped[Numeric | None] = mapped_column(Numeric(6, 3))
    report: Mapped[dict | None] = mapped_column(JSONB)
    agents_completed: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    agents_abstained: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    model_versions: Mapped[dict | None] = mapped_column(JSONB)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    submission: Mapped["Submission"] = relationship(back_populates="evaluation")
    agent_results: Mapped[list["AgentResult"]] = relationship(
        back_populates="evaluation", lazy="selectin", passive_deletes="all"
    )
