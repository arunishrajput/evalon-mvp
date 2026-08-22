"""Embeds chunks and persists them as `repo_embeddings` rows.

Runs inside `ModelQueueManager.embedding_lock` for the whole batch — this is
a background job, not the interactive per-message path (`app/chatbot/`),
which acquires and releases the lock once per user query instead. A lock
timeout here is logged and skipped, never raised: the mentor is simply
unavailable until a retry, per P3.
"""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_provider import LLMProviderProtocol
from app.core.exceptions import ModelUnavailableError
from app.core.model_queue import ModelQueueManager
from app.embedding.chunker import Chunk
from app.models.repo_embedding import RepoEmbedding

logger = structlog.get_logger("evalon")


async def generate_and_store_embeddings(
    *,
    session: AsyncSession,
    submission_id: uuid.UUID,
    chunks: list[Chunk],
    llm_provider: LLMProviderProtocol,
    model_queue: ModelQueueManager,
    lock_timeout: float = 120,
) -> int:
    """Embed every chunk and persist it. Returns the count stored. Never raises."""
    if not chunks:
        return 0

    try:
        async with model_queue.embedding_lock(f"embed:{submission_id}", timeout=lock_timeout):
            stored = 0
            for chunk in chunks:
                try:
                    vector = await llm_provider.embed(chunk.content)
                except (ModelUnavailableError, TimeoutError) as exc:
                    logger.warning("embedding_chunk_failed", submission_id=str(submission_id), error=str(exc))
                    continue
                session.add(
                    RepoEmbedding(
                        submission_id=submission_id,
                        chunk_type=chunk.chunk_type,
                        chunk_content=chunk.content,
                        embedding=vector,
                        chunk_metadata=chunk.metadata,
                    )
                )
                stored += 1
            await session.commit()
            return stored
    except ModelUnavailableError as exc:
        logger.warning("embedding_lock_unavailable", submission_id=str(submission_id), error=str(exc))
        return 0
