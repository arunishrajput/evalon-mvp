"""Redis-backed event bus for SSE progress: buffered replay list + live pub/sub.

The ARQ worker (a producer) and the API's SSE routes (a consumer) run in
different containers, so this goes through Redis rather than an in-process
queue — see `02-ARCHITECTURE.md` §6. `EventBus.subscribe` always replays the
buffered list before yielding live events, so a client that reconnects
mid-evaluation sees the whole timeline, not just what arrives next.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from functools import lru_cache

import redis.asyncio as redis_async
from redis.asyncio import Redis

from app.config import get_settings

_BUFFER_MAX_LEN = 200
_BUFFER_TTL_SECONDS = 7200

TERMINAL_EVENT_TYPES = frozenset({"completed", "degraded", "failed"})


def _list_key(channel: str) -> str:
    """Redis key for a channel's capped replay buffer."""
    return f"evalon:events:{channel}"


def _seq_key(channel: str) -> str:
    """Redis key for a channel's monotonic sequence counter."""
    return f"evalon:events:{channel}:seq"


class EventBus:
    """Publishes to and replays from a per-channel Redis list + pub/sub pair."""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def publish_event(self, channel: str, event_type: str, data: dict) -> dict:
        """Append an event to `channel`'s replay buffer and publish it live.

        `seq` (monotonic, per channel) and an ISO `timestamp` are injected
        into `data` so every event — not just `progress` — can be deduped by
        a reconnecting client. Returns the full envelope that was stored.
        """
        seq = await self._redis.incr(_seq_key(channel))
        await self._redis.expire(_seq_key(channel), _BUFFER_TTL_SECONDS)
        envelope = {
            "event": event_type,
            "data": {**data, "seq": seq, "timestamp": datetime.now(timezone.utc).isoformat()},
        }
        payload = json.dumps(envelope)

        list_key = _list_key(channel)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.rpush(list_key, payload)
            pipe.ltrim(list_key, -_BUFFER_MAX_LEN, -1)
            pipe.expire(list_key, _BUFFER_TTL_SECONDS)
            pipe.publish(channel, payload)
            await pipe.execute()

        return envelope

    async def subscribe(self, channel: str) -> AsyncIterator[dict]:
        """Yield every buffered event, then every live event, deduped by `seq`.

        Subscribes to pub/sub *before* reading the replay list, so an event
        published in the gap between the two isn't lost — it arrives twice
        (once via replay, once live) and is dropped by the `seq` dedup below.
        """
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(channel)
        last_seq = 0
        try:
            buffered = await self._redis.lrange(_list_key(channel), 0, -1)
            for raw in buffered:
                envelope = json.loads(raw)
                last_seq = envelope["data"]["seq"]
                yield envelope

            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                envelope = json.loads(message["data"])
                seq = envelope["data"]["seq"]
                if seq <= last_seq:
                    continue
                last_seq = seq
                yield envelope
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()


@lru_cache
def get_event_bus() -> EventBus:
    """Return the process-wide `EventBus`, backed by the configured Redis."""
    settings = get_settings()
    redis_client = redis_async.from_url(settings.redis_url)
    return EventBus(redis_client=redis_client)
