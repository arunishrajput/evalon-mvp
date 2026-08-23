"""manual rank override columns on rankings

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-23

Adds the columns needed for a human-review step between "ranks computed"
and "ranks published": `computed_rank`/`computed_percentile` preserve the
algorithm's own output as an audit trail even once an admin manually
reorders, and `manual_override`/`overridden_by`/`overridden_at` record
that a reorder happened and who did it. `rank`/`percentile` remain the
columns everything else reads (the "effective" values) — they just may
now diverge from `computed_rank`/`computed_percentile` on a reordered row.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("rankings", sa.Column("computed_rank", sa.Integer(), nullable=True))
    op.add_column("rankings", sa.Column("computed_percentile", sa.Numeric(5, 2), nullable=True))
    op.add_column(
        "rankings", sa.Column("manual_override", sa.Boolean(), nullable=False, server_default=sa.text("false"))
    )
    op.add_column(
        "rankings",
        sa.Column("overridden_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
    )
    op.add_column("rankings", sa.Column("overridden_at", sa.DateTime(timezone=True), nullable=True))

    # Backfill: pre-existing rows were always algorithmically computed, so computed_* == rank/percentile.
    op.execute("UPDATE rankings SET computed_rank = rank, computed_percentile = percentile")
    op.alter_column("rankings", "computed_rank", nullable=False)


def downgrade() -> None:
    op.drop_column("rankings", "overridden_at")
    op.drop_column("rankings", "overridden_by")
    op.drop_column("rankings", "manual_override")
    op.drop_column("rankings", "computed_percentile")
    op.drop_column("rankings", "computed_rank")
