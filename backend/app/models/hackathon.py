"""`hackathons`.

Finalization does not live here — `finalized`, `finalized_at`, and
`finalized_by` are columns on `rankings`. `hackathons.status = 'finalized'`
is the coarse state; the rankings rows carry the audit trail.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.database import Base
from app.models.enums import HackathonStatus, pg_enum

if TYPE_CHECKING:
    from app.models.criterion import Criterion
    from app.models.hackathon_participant import HackathonParticipant
    from app.models.hackathon_stats import HackathonStats
    from app.models.submission import Submission
    from app.models.user import User


class Hackathon(Base):
    """An event with weighted judging criteria that participants submit repos to."""

    __tablename__ = "hackathons"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    admin_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[HackathonStatus] = mapped_column(
        pg_enum(HackathonStatus, "hackathon_status"),
        server_default=HackathonStatus.DRAFT.value,
    )
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    max_submissions: Mapped[int] = mapped_column(Integer, server_default=text("100"))
    settings: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), onupdate=text("now()")
    )

    admin: Mapped["User"] = relationship(back_populates="hackathons_admin", foreign_keys=[admin_id])
    criteria: Mapped[list["Criterion"]] = relationship(
        back_populates="hackathon", lazy="selectin", order_by="Criterion.display_order", passive_deletes="all"
    )
    participants: Mapped[list["HackathonParticipant"]] = relationship(back_populates="hackathon", passive_deletes="all")
    submissions: Mapped[list["Submission"]] = relationship(back_populates="hackathon", passive_deletes="all")
    stats: Mapped["HackathonStats | None"] = relationship(
        back_populates="hackathon", uselist=False, passive_deletes="all"
    )
