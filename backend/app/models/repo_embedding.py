"""`repo_embeddings`.

Delta D1: the JSONB column is `chunk_metadata`, not `metadata` — `metadata`
is reserved on SQLAlchemy declarative classes and raises at import time.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.submission import Submission


class RepoEmbedding(Base):
    """One embedded chunk of a submission's repository content, for the mentor chatbot's retrieval."""

    __tablename__ = "repo_embeddings"
    __table_args__ = (Index("ix_repo_embeddings_submission_id", "submission_id"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False
    )
    chunk_type: Mapped[str | None] = mapped_column(String(100))
    chunk_content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(768))
    chunk_metadata: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    submission: Mapped["Submission"] = relationship(back_populates="embeddings")
