"""`hackathon_stats` — denormalized aggregates for the admin dashboard."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.hackathon import Hackathon


class HackathonStats(Base):
    """Precomputed aggregate stats for one hackathon, refreshed as submissions progress."""

    __tablename__ = "hackathon_stats"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    total_submissions: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    evaluations_completed: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    evaluations_in_progress: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    evaluations_queued: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    evaluations_failed: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    score_distribution: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    tech_stack_frequency: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    avg_score: Mapped[Numeric | None] = mapped_column(Numeric(6, 3))
    top5_preview: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), onupdate=text("now()")
    )

    hackathon: Mapped["Hackathon"] = relationship(back_populates="stats")
