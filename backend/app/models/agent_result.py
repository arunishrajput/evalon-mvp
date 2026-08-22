"""`agent_results` — one row per agent per evaluation.

`criterion_id` is a real FK to `criteria` — the aggregator joins on it to
map an agent's score onto a weighted criterion.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Boolean, DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.criterion import Criterion
    from app.models.evaluation import Evaluation


class AgentResult(Base):
    """A single specialized agent's score, evidence, and reasoning for one evaluation."""

    __tablename__ = "agent_results"
    __table_args__ = (UniqueConstraint("evaluation_id", "agent_id", name="uq_agent_results_evaluation_agent"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    evaluation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False
    )
    agent_id: Mapped[str] = mapped_column(String(100), nullable=False)
    criterion_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("criteria.id", ondelete="CASCADE"), nullable=False
    )
    score_raw: Mapped[Numeric | None] = mapped_column(Numeric(6, 3))
    confidence: Mapped[Numeric | None] = mapped_column(Numeric(4, 3))
    evidence: Mapped[list | None] = mapped_column(JSONB)
    top_evidence: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    strengths: Mapped[list | None] = mapped_column(JSONB)
    weaknesses: Mapped[list | None] = mapped_column(JSONB)
    reasoning: Mapped[str | None] = mapped_column(Text)
    abstained: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    abstain_reason: Mapped[str | None] = mapped_column(Text)
    fallback_used: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    model_version: Mapped[str | None] = mapped_column(String(100))
    processing_time_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    evaluation: Mapped["Evaluation"] = relationship(back_populates="agent_results")
    criterion: Mapped["Criterion"] = relationship(back_populates="agent_results")
