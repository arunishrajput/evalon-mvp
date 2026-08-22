"""hnsw index on repo_embeddings

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-22

Deliberately separate from 0001. Building an HNSW index on an empty table
is slower than building it after data exists, and Postgres ignores it on
tiny tables anyway (02-ARCHITECTURE.md §5.2). Run this after the seed
script — or after real submissions — has populated `repo_embeddings`.
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_repo_embeddings_embedding_hnsw "
        "ON repo_embeddings USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_repo_embeddings_embedding_hnsw")
