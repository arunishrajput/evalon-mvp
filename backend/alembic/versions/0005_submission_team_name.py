"""team name on submissions

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-23

Adds `submissions.team_name` — the free-text team name a participant
enters at submit time, used everywhere the UI previously showed the raw
`<owner>/<repo>` GitHub `full_name` (dashboard, rankings, exported PDF).
Nullable: submissions created before this migration have no team name and
fall back to `repo_name`/`repo_url` in the UI, same pattern as `0004`'s
`category` backfill. New submissions require it at the API layer
(`SubmissionCreate.team_name`), not at the DB layer, since a DB-level
NOT NULL would need a synthetic backfill value for existing rows.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("submissions", sa.Column("team_name", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("submissions", "team_name")
