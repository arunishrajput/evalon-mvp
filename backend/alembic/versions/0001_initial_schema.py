"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-22

Hand-written per 02-ARCHITECTURE.md §5 (delta D3: Postgres enums are
declared explicitly here, never via autogenerate). The HNSW index on
`repo_embeddings.embedding` is deliberately deferred to migration 0002 —
building it on an empty table is slower, and Postgres ignores it on tiny
tables anyway.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ENUMS = {
    "user_role": ("admin", "participant"),
    "hackathon_status": ("draft", "active", "evaluating", "finalized"),
    "submission_status": ("pending", "cloning", "analyzing", "evaluating", "completed", "failed"),
    "evaluation_status": ("pending", "running", "completed", "failed", "degraded"),
    "chat_role": ("user", "assistant"),
}


def _enum(name: str) -> postgresql.ENUM:
    """Reference an enum type created by `upgrade()` without re-creating it."""
    return postgresql.ENUM(*_ENUMS[name], name=name, create_type=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    bind = op.get_bind()
    for name, values in _ENUMS.items():
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255)),
        sa.Column("role", _enum("user_role"), nullable=False, server_default="participant"),
        sa.Column("is_active", sa.Boolean, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "hackathons",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("admin_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", _enum("hackathon_status"), server_default="draft"),
        sa.Column("start_date", sa.DateTime(timezone=True)),
        sa.Column("end_date", sa.DateTime(timezone=True)),
        sa.Column("max_submissions", sa.Integer, server_default="100"),
        sa.Column("settings", postgresql.JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "hackathon_participants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("hackathon_id", "user_id", name="uq_hackathon_participants_hackathon_user"),
    )

    op.create_table(
        "criteria",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("weight", sa.Numeric(4, 3), nullable=False),
        sa.Column("agent_id", sa.String(100)),
        sa.Column("display_order", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "submissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("repo_url", sa.String(500), nullable=False),
        sa.Column("repo_name", sa.String(255)),
        sa.Column("repo_description", sa.Text),
        sa.Column("tech_stack", postgresql.JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", _enum("submission_status"), server_default="pending"),
        sa.Column("error_message", sa.Text),
        sa.Column("degraded", sa.Boolean, server_default=sa.text("false")),
        sa.Column("degraded_reason", sa.Text),
        sa.Column("attempt", sa.Integer, server_default="1"),
        sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("clone_completed_at", sa.DateTime(timezone=True)),
        sa.Column("analysis_completed_at", sa.DateTime(timezone=True)),
        sa.Column("evaluation_completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_submissions_hackathon_status", "submissions", ["hackathon_id", "status"])
    op.create_index("ix_submissions_hackathon_id", "submissions", ["hackathon_id"])
    op.create_index(
        "uq_submissions_hackathon_user_active",
        "submissions",
        ["hackathon_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'failed'"),
    )

    op.create_table(
        "evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("submission_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", _enum("evaluation_status"), server_default="pending"),
        sa.Column("final_score", sa.Numeric(6, 3)),
        sa.Column("report", postgresql.JSONB),
        sa.Column("agents_completed", postgresql.JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("agents_abstained", postgresql.JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("model_versions", postgresql.JSONB),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "agent_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_id", sa.String(100), nullable=False),
        sa.Column("criterion_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("criteria.id", ondelete="CASCADE"), nullable=False),
        sa.Column("score_raw", sa.Numeric(6, 3)),
        sa.Column("confidence", sa.Numeric(4, 3)),
        sa.Column("evidence", postgresql.JSONB),
        sa.Column("top_evidence", postgresql.JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("strengths", postgresql.JSONB),
        sa.Column("weaknesses", postgresql.JSONB),
        sa.Column("reasoning", sa.Text),
        sa.Column("abstained", sa.Boolean, server_default=sa.text("false")),
        sa.Column("abstain_reason", sa.Text),
        sa.Column("fallback_used", sa.Boolean, server_default=sa.text("false")),
        sa.Column("prompt_version", sa.String(50)),
        sa.Column("model_version", sa.String(100)),
        sa.Column("processing_time_ms", sa.Integer),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("evaluation_id", "agent_id", name="uq_agent_results_evaluation_agent"),
    )

    op.create_table(
        "rankings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submission_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank", sa.Integer, nullable=False),
        sa.Column("percentile", sa.Numeric(5, 2)),
        sa.Column("normalized_score", sa.Numeric(6, 3)),
        sa.Column("finalized", sa.Boolean, server_default=sa.text("false")),
        sa.Column("finalized_at", sa.DateTime(timezone=True)),
        sa.Column("finalized_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("computation_metadata", postgresql.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("hackathon_id", "submission_id", name="uq_rankings_hackathon_submission"),
    )
    op.create_index("ix_rankings_hackathon_rank", "rankings", ["hackathon_id", "rank"])

    op.create_table(
        "hackathon_stats",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("total_submissions", sa.Integer, server_default="0"),
        sa.Column("evaluations_completed", sa.Integer, server_default="0"),
        sa.Column("evaluations_in_progress", sa.Integer, server_default="0"),
        sa.Column("evaluations_queued", sa.Integer, server_default="0"),
        sa.Column("evaluations_failed", sa.Integer, server_default="0"),
        sa.Column("score_distribution", postgresql.JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("tech_stack_frequency", postgresql.JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("avg_score", sa.Numeric(6, 3)),
        sa.Column("top5_preview", postgresql.JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "chat_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("submission_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hackathon_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("last_message_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", _enum("chat_role"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("retrieved_chunks", postgresql.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    op.create_table(
        "repo_embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("submission_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_type", sa.String(100)),
        sa.Column("chunk_content", sa.Text, nullable=False),
        sa.Column("embedding", Vector(768)),
        sa.Column("chunk_metadata", postgresql.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_repo_embeddings_submission_id", "repo_embeddings", ["submission_id"])


def downgrade() -> None:
    op.drop_table("repo_embeddings")
    op.drop_table("chat_messages")
    op.drop_table("chat_sessions")
    op.drop_table("hackathon_stats")
    op.drop_table("rankings")
    op.drop_table("agent_results")
    op.drop_table("evaluations")
    op.drop_table("submissions")
    op.drop_table("criteria")
    op.drop_table("hackathon_participants")
    op.drop_table("hackathons")
    op.drop_table("users")

    bind = op.get_bind()
    for name, values in _ENUMS.items():
        postgresql.ENUM(*values, name=name).drop(bind, checkfirst=True)

    op.execute("DROP EXTENSION IF EXISTS vector")
