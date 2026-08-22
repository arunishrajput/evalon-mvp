"""`criteria` — weighted judging criteria per hackathon."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.agent_result import AgentResult
    from app.models.hackathon import Hackathon


class Criterion(Base):
    """A single weighted judging criterion. Weights must sum to 1.0 per hackathon."""

    __tablename__ = "criteria"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    weight: Mapped[Numeric] = mapped_column(Numeric(4, 3), nullable=False)
    agent_id: Mapped[str | None] = mapped_column(String(100))
    display_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    hackathon: Mapped["Hackathon"] = relationship(back_populates="criteria")
    agent_results: Mapped[list["AgentResult"]] = relationship(back_populates="criterion")
