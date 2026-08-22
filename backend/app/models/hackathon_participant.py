"""`hackathon_participants` — join table between hackathons and users."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.hackathon import Hackathon
    from app.models.user import User


class HackathonParticipant(Base):
    """Records that a user joined a hackathon."""

    __tablename__ = "hackathon_participants"
    __table_args__ = (UniqueConstraint("hackathon_id", "user_id", name="uq_hackathon_participants_hackathon_user"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    hackathon: Mapped["Hackathon"] = relationship(back_populates="participants")
    user: Mapped["User"] = relationship(back_populates="participations")
