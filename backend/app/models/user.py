"""`users` — organizers and participants."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import UserRole, pg_enum

if TYPE_CHECKING:
    from app.models.chat_session import ChatSession
    from app.models.hackathon import Hackathon
    from app.models.hackathon_participant import HackathonParticipant
    from app.models.submission import Submission


class User(Base):
    """An admin (organizer) or participant account."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        pg_enum(UserRole, "user_role"), nullable=False, server_default=UserRole.PARTICIPANT.value
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), onupdate=text("now()")
    )

    hackathons_admin: Mapped[list["Hackathon"]] = relationship(
        back_populates="admin", foreign_keys="Hackathon.admin_id", passive_deletes="all"
    )
    participations: Mapped[list["HackathonParticipant"]] = relationship(back_populates="user", passive_deletes="all")
    submissions: Mapped[list["Submission"]] = relationship(back_populates="user", passive_deletes="all")
    chat_sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user", passive_deletes="all")
