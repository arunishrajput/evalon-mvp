"""Top-k retrieval by cosine similarity, scoped to one submission in SQL.

`02-ARCHITECTURE.md` §5.5: this is a privacy boundary, not a filter — the
`WHERE submission_id = :submission_id` clause lives in the query itself so a
participant's mentor context can never contain another participant's code,
regardless of what application code calls this function with.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repo_embedding import RepoEmbedding

_TOP_K = 5


async def retrieve_top_chunks(
    session: AsyncSession, submission_id: uuid.UUID, query_embedding: list[float], k: int = _TOP_K
) -> list[RepoEmbedding]:
    """Return the `k` chunks belonging to `submission_id` closest to `query_embedding` by cosine distance."""
    stmt = (
        select(RepoEmbedding)
        .where(RepoEmbedding.submission_id == submission_id)
        .order_by(RepoEmbedding.embedding.cosine_distance(query_embedding))
        .limit(k)
    )
    result = await session.scalars(stmt)
    return list(result.all())


async def has_embeddings(session: AsyncSession, submission_id: uuid.UUID) -> bool:
    """Whether at least one `repo_embedding` row exists for this submission — the mentor's readiness gate."""
    stmt = select(RepoEmbedding.id).where(RepoEmbedding.submission_id == submission_id).limit(1)
    return (await session.scalar(stmt)) is not None
