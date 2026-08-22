"""Redis-backed serialization for the native Ollama host.

Invariant I1 (`02-ARCHITECTURE.md` §2): one inference at a time, always.
`ModelQueueManager` is the only place permitted to call Ollama's `/api/ps`
and `/api/generate` (the latter only for the `keep_alive=0` eviction
trick). Real inference/embedding calls belong to `app.agents.llm_provider`,
whose callers must already hold a lock acquired here.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache

import httpx
import redis.asyncio as redis_async
import structlog
from redis.asyncio import Redis
from redis.exceptions import RedisError, WatchError

from app.config import get_settings
from app.core.exceptions import ModelUnavailableError

logger = structlog.get_logger("evalon")

INFERENCE_MODEL = "qwen2.5-coder:7b"
EMBEDDING_MODEL = "nomic-embed-text"

_LOCK_KEY = "evalon:model:lock"
_EMBED_LOCK_KEY = "evalon:model:embed_lock"
_CURRENT_KEY = "evalon:model:current"
_WAITING_KEY = "evalon:model:waiting"

_LOCK_TTL_MS = 600_000
_POLL_INITIAL_SECONDS = 0.05
_POLL_MAX_SECONDS = 1.0
_RELEASE_MAX_RETRIES = 5
_AVERAGE_INFERENCE_SECONDS = 5.0
_EMBEDDING_PRIORITY = 2  # P2, per the priority table


def _decode(value: bytes | str | None) -> str | None:
    """Normalize a Redis reply that may be bytes, str, or None."""
    if value is None:
        return None
    return value.decode() if isinstance(value, bytes) else value


class ModelQueueManager:
    """Acquires/releases the Redis locks that serialize access to Ollama."""

    def __init__(self, redis_client: Redis, ollama_base_url: str, embed_coexist: bool) -> None:
        self._redis = redis_client
        self._base_url = ollama_base_url.rstrip("/")
        self._embed_coexist = embed_coexist

    @asynccontextmanager
    async def inference_lock(
        self, requester_id: str, priority: int = 2, timeout: float = 300
    ) -> AsyncIterator[None]:
        """Acquire exclusive access to the inference model for the duration of the block."""
        token = await self._acquire(_LOCK_KEY, requester_id, priority, timeout)
        if not self._embed_coexist:
            await self._evict(EMBEDDING_MODEL)
        await self._redis.set(_CURRENT_KEY, INFERENCE_MODEL)
        try:
            yield
        finally:
            if await self._release(_LOCK_KEY, token):
                await self._redis.delete(_CURRENT_KEY)

    @asynccontextmanager
    async def embedding_lock(self, requester_id: str, timeout: float = 120) -> AsyncIterator[None]:
        """Acquire access to the embedding model.

        When `EMBED_COEXIST` is true, this serializes only against other
        embedding calls (a separate lock key) — the inference model stays
        resident, since `nomic-embed-text` is small enough to coexist with
        it in memory. When false, it contends for the *same* lock as
        `inference_lock` and force-evicts the inference model first, since
        keeping only one large model resident requires evict-then-load
        exclusivity (paid as a 30-60s reload cost on <16GB hosts).
        """
        lock_key = _EMBED_LOCK_KEY if self._embed_coexist else _LOCK_KEY
        token = await self._acquire(lock_key, requester_id, _EMBEDDING_PRIORITY, timeout)
        if not self._embed_coexist:
            await self._evict(INFERENCE_MODEL)
        await self._redis.set(_CURRENT_KEY, EMBEDDING_MODEL)
        try:
            yield
        finally:
            if await self._release(lock_key, token):
                await self._redis.delete(_CURRENT_KEY)

    async def _evict(self, model_name: str) -> None:
        """Force Ollama to unload `model_name` immediately via `keep_alive=0`.

        Best-effort: a failed eviction costs a slower reload later, not
        correctness, so it never raises.
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(
                    f"{self._base_url}/api/generate",
                    json={"model": model_name, "keep_alive": 0},
                )
        except (httpx.HTTPError, TimeoutError) as exc:
            logger.warning("model_queue_evict_failed", model=model_name, error=str(exc))

    async def health_check(self) -> dict:
        """Report Ollama reachability, configured models, current holder, and queue depth."""
        reachable, loaded_models = await self._probe_ollama()
        holder_raw = await self._redis.get(_LOCK_KEY)
        current_raw = await self._redis.get(_CURRENT_KEY)
        depth = await self._redis.zcard(_WAITING_KEY)
        ttl_ms = await self._redis.pttl(_LOCK_KEY)
        current = _decode(current_raw)

        # A holder has claimed `current` via `_redis.set(_CURRENT_KEY, ...)` the
        # instant it acquires the lock, but Ollama's own `/api/ps` only reports a
        # model as loaded once it's actually resident — the gap between those two
        # moments (a cold load, or an evict-then-reload swap when embeddings and
        # inference can't coexist) is a real "a swap is in progress" signal, not
        # a guess.
        loading = current is not None and current not in loaded_models

        return {
            "reachable": reachable,
            "models": {"inference": INFERENCE_MODEL, "embedding": EMBEDDING_MODEL},
            "loaded_models": loaded_models,
            "current": current,
            "holder": _decode(holder_raw),
            "queue_depth": depth,
            "eta_seconds": self._estimate_eta(ttl_ms, depth),
            "embed_coexist": self._embed_coexist,
            "loading": loading,
        }

    async def _probe_ollama(self) -> tuple[bool, list[str]]:
        """Hit Ollama's `/api/ps` to check reachability and currently loaded models."""
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(f"{self._base_url}/api/ps")
                response.raise_for_status()
                models = [m.get("name") for m in response.json().get("models", [])]
                return True, models
        except (httpx.HTTPError, TimeoutError) as exc:
            logger.warning("model_queue_ollama_unreachable", error=str(exc))
            return False, []

    @staticmethod
    def _estimate_eta(ttl_ms: int | None, depth: int) -> float:
        """Best-effort wait estimate: remaining hold time plus one slot per queued waiter."""
        remaining = max(ttl_ms, 0) / 1000 if ttl_ms and ttl_ms > 0 else 0.0
        return round(remaining + depth * _AVERAGE_INFERENCE_SECONDS, 1)

    async def _acquire(self, lock_key: str, requester_id: str, priority: int, timeout: float) -> str:
        """Poll for the lock with backoff, honouring priority order among waiters.

        Never blocks forever, never raises anything other than
        `ModelUnavailableError` — a Redis outage is treated the same as a
        busy model, since waiting it out is not actionable here.
        """
        token = uuid.uuid4().hex
        member = f"{requester_id}:{token}"
        score = priority * 10**13 + int(time.time() * 1000)
        deadline = time.monotonic() + timeout
        backoff = _POLL_INITIAL_SECONDS

        try:
            await self._redis.zadd(_WAITING_KEY, {member: score})
            while True:
                if await self._try_acquire_if_first(lock_key, member, token):
                    return token
                if time.monotonic() >= deadline:
                    raise ModelUnavailableError(
                        f"The evaluation model is busy (requester={requester_id}). "
                        f"Timed out after {timeout}s."
                    )
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, _POLL_MAX_SECONDS)
        except RedisError as exc:
            raise ModelUnavailableError(f"Model queue unavailable: {exc}") from exc
        finally:
            await self._redis.zrem(_WAITING_KEY, member)

    async def _try_acquire_if_first(self, lock_key: str, member: str, token: str) -> bool:
        """Attempt SET NX only if this requester is the highest-priority waiter."""
        rank = await self._redis.zrank(_WAITING_KEY, member)
        if rank != 0:
            return False
        acquired = await self._redis.set(lock_key, token, nx=True, px=_LOCK_TTL_MS)
        return bool(acquired)

    async def _release(self, lock_key: str, token: str) -> bool:
        """Compare-and-delete: only release if this token still holds the lock."""
        for _ in range(_RELEASE_MAX_RETRIES):
            try:
                async with self._redis.pipeline(transaction=True) as pipe:
                    await pipe.watch(lock_key)
                    current = await pipe.get(lock_key)
                    if _decode(current) != token:
                        await pipe.unwatch()
                        return False
                    pipe.multi()
                    pipe.delete(lock_key)
                    await pipe.execute()
                    return True
            except WatchError:
                continue
        logger.warning("model_queue_release_gave_up", lock_key=lock_key)
        return False


@lru_cache
def get_model_queue_manager() -> ModelQueueManager:
    """Return the process-wide `ModelQueueManager`, backed by the configured Redis."""
    settings = get_settings()
    redis_client = redis_async.from_url(settings.redis_url)
    return ModelQueueManager(
        redis_client=redis_client,
        ollama_base_url=settings.ollama_base_url,
        embed_coexist=settings.embed_coexist,
    )
