"""ARQ job enqueueing from the API process.

The API and the worker are separate containers; the worker owns its own
connection via `WorkerSettings.redis_settings` in `worker.py`. This module
owns the API-side pool used to enqueue jobs onto the same Redis queue.
"""

from __future__ import annotations

from arq import ArqRedis, create_pool
from arq.connections import RedisSettings

from app.config import get_settings

_pool: ArqRedis | None = None


async def get_arq_pool() -> ArqRedis:
    """Return the process-wide ARQ Redis pool, created lazily on first use."""
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    return _pool


async def enqueue_ingest_repository(submission_id: str) -> None:
    """Enqueue the real `ingest_repository` job for a freshly created submission."""
    pool = await get_arq_pool()
    await pool.enqueue_job("ingest_repository", submission_id)
