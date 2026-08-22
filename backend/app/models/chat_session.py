"""`chat_sessions` — one mentor chatbot conversation about one submission."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.chat_message import ChatMessage
    from app.models.hackathon import Hackathon
    from app.models.submission import Submission
    from app.models.user import User


class ChatSession(Base):
    """A mentor chatbot conversation scoped to one user, submission, and hackathon."""

    __tablename__ = "chat_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="chat_sessions")
    submission: Mapped["Submission"] = relationship(back_populates="chat_sessions")
    hackathon: Mapped["Hackathon"] = relationship()
    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", lazy="selectin", passive_deletes="all"
    )
