"""Tests for the Redis event bus: replay-before-subscribe, seq, and the LTRIM cap.

Uses fakeredis so these run with no real Redis and in milliseconds.
"""

from __future__ import annotations

import asyncio
import json

import pytest
from fakeredis import FakeAsyncRedis

from app.core.events import EventBus, _list_key


@pytest.fixture
def bus() -> EventBus:
    """A fresh bus backed by an isolated fakeredis instance per test."""
    return EventBus(redis_client=FakeAsyncRedis())


async def test_seq_is_monotonic_per_channel(bus: EventBus) -> None:
    first = await bus.publish_event("chan", "progress", {"progress_pct": 10})
    second = await bus.publish_event("chan", "progress", {"progress_pct": 50})
    other_channel = await bus.publish_event("other", "progress", {"progress_pct": 1})

    assert first["data"]["seq"] == 1
    assert second["data"]["seq"] == 2
    assert other_channel["data"]["seq"] == 1


async def test_late_subscriber_replays_full_backlog_before_live_events(bus: EventBus) -> None:
    await bus.publish_event("chan", "progress", {"progress_pct": 10})
    await bus.publish_event("chan", "progress", {"progress_pct": 50})
    await bus.publish_event("chan", "completed", {"final_score": 90})

    received = []
    async for envelope in bus.subscribe("chan"):
        received.append(envelope)
        if envelope["event"] == "completed":
            break

    assert [e["data"]["seq"] for e in received] == [1, 2, 3]
    assert [e["event"] for e in received] == ["progress", "progress", "completed"]


async def test_ltrim_caps_buffer_at_200(bus: EventBus) -> None:
    for i in range(250):
        await bus.publish_event("chan", "progress", {"progress_pct": i})

    buffered = await bus._redis.lrange(_list_key("chan"), 0, -1)
    assert len(buffered) == 200
    oldest = json.loads(buffered[0])
    newest = json.loads(buffered[-1])
    assert oldest["data"]["seq"] == 51
    assert newest["data"]["seq"] == 250


async def test_late_subscriber_receives_backlog_then_new_live_events(bus: EventBus) -> None:
    await bus.publish_event("chan", "progress", {"progress_pct": 10})

    received: list[dict] = []

    async def consume() -> None:
        async for envelope in bus.subscribe("chan"):
            received.append(envelope)
            if len(received) == 2:
                return

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.1)  # let subscribe() subscribe before the live publish
    await bus.publish_event("chan", "progress", {"progress_pct": 90})
    await asyncio.wait_for(task, timeout=2)

    assert [e["data"]["seq"] for e in received] == [1, 2]
    assert [e["data"]["progress_pct"] for e in received] == [10, 90]
