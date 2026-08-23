"""`rankings` — computed leaderboard rows. `finalized` is the participant-visibility gate.

`rank`/`percentile` are the effective, published values — everything reads these.
`computed_rank`/`computed_percentile` preserve the algorithm's own output as an
audit trail even after a manual reorder (`manual_override`), so a human override
is always distinguishable from the deterministic computation it replaced.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Boolean, DateTime

from app.database import Base

if TYPE_CHECKING:
    from app.models.hackathon import Hackathon
    from app.models.submission import Submission
    from app.models.user import User


class Ranking(Base):
    """A submission's computed rank within its hackathon."""

    __tablename__ = "rankings"
    __table_args__ = (UniqueConstraint("hackathon_id", "submission_id", name="uq_rankings_hackathon_submission"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    hackathon_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False
    )
    submission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    percentile: Mapped[Numeric | None] = mapped_column(Numeric(5, 2))
    normalized_score: Mapped[Numeric | None] = mapped_column(Numeric(6, 3))
    computed_rank: Mapped[int] = mapped_column(Integer, nullable=False)
    computed_percentile: Mapped[Numeric | None] = mapped_column(Numeric(5, 2))
    manual_override: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    overridden_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    overridden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalized: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalized_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE")
    )
    computation_metadata: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))

    hackathon: Mapped["Hackathon"] = relationship()
    submission: Mapped["Submission"] = relationship(back_populates="ranking")
    finalized_by_user: Mapped["User | None"] = relationship(foreign_keys=[finalized_by])
    overridden_by_user: Mapped["User | None"] = relationship(foreign_keys=[overridden_by])
