"""Tests for ModelQueueManager: acquisition, release, timeout, and priority ordering.

Uses fakeredis so these run with no real Redis and in milliseconds.
"""

from __future__ import annotations

import asyncio
import time

import pytest
from fakeredis import FakeAsyncRedis

from app.core.exceptions import ModelUnavailableError
from app.core.model_queue import _LOCK_KEY, ModelQueueManager


@pytest.fixture
def manager() -> ModelQueueManager:
    """A fresh manager backed by an isolated fakeredis instance per test."""
    return ModelQueueManager(
        redis_client=FakeAsyncRedis(),
        ollama_base_url="http://ollama.invalid:11434",
        embed_coexist=True,
    )


async def test_acquire_and_release(manager: ModelQueueManager) -> None:
    async with manager.inference_lock("req-1", priority=0, timeout=5):
        assert await manager._redis.get(_LOCK_KEY) is not None
    assert await manager._redis.get(_LOCK_KEY) is None


async def test_second_acquire_blocks_then_succeeds(manager: ModelQueueManager) -> None:
    order: list[str] = []

    async def holder() -> None:
        async with manager.inference_lock("req-1", priority=0, timeout=5):
            order.append("req-1-start")
            await asyncio.sleep(0.3)
            order.append("req-1-end")

    async def waiter() -> None:
        await asyncio.sleep(0.05)
        async with manager.inference_lock("req-2", priority=0, timeout=5):
            order.append("req-2-start")

    await asyncio.gather(holder(), waiter())
    assert order == ["req-1-start", "req-1-end", "req-2-start"]


async def test_timeout_raises_model_unavailable(manager: ModelQueueManager) -> None:
    async def hold_for_a_while() -> None:
        async with manager.inference_lock("req-1", priority=0, timeout=5):
            await asyncio.sleep(1.0)

    holder_task = asyncio.create_task(hold_for_a_while())
    await asyncio.sleep(0.05)

    with pytest.raises(ModelUnavailableError):
        async with manager.inference_lock("req-2", priority=0, timeout=0.2):
            pass

    await holder_task


async def test_holder_token_prevents_foreign_release(manager: ModelQueueManager) -> None:
    real_token = await manager._acquire(_LOCK_KEY, "req-1", priority=0, timeout=5)

    assert await manager._release(_LOCK_KEY, "not-the-real-token") is False
    assert await manager._redis.get(_LOCK_KEY) is not None

    assert await manager._release(_LOCK_KEY, real_token) is True
    assert await manager._redis.get(_LOCK_KEY) is None


async def test_priority_ordering(manager: ModelQueueManager) -> None:
    order: list[str] = []

    async def holder() -> None:
        async with manager.inference_lock("holder", priority=0, timeout=5):
            order.append("holder-start")
            await asyncio.sleep(0.2)
            order.append("holder-end")

    async def low_priority_waiter() -> None:
        await asyncio.sleep(0.02)
        async with manager.inference_lock("low", priority=3, timeout=5):
            order.append("low-start")

    async def high_priority_waiter() -> None:
        await asyncio.sleep(0.05)  # arrives after low, but P0 outranks P3
        async with manager.inference_lock("high", priority=0, timeout=5):
            order.append("high-start")

    await asyncio.gather(holder(), low_priority_waiter(), high_priority_waiter())

    assert order == ["holder-start", "holder-end", "high-start", "low-start"]


async def test_three_concurrent_requesters_serialize(manager: ModelQueueManager) -> None:
    intervals: list[tuple[float, float]] = []

    async def worker(requester_id: str) -> None:
        async with manager.inference_lock(requester_id, priority=0, timeout=5):
            start = time.monotonic()
            await asyncio.sleep(0.1)
            end = time.monotonic()
            intervals.append((start, end))

    await asyncio.gather(worker("a"), worker("b"), worker("c"))

    assert len(intervals) == 3
    intervals.sort()
    for (_, end_current), (start_next, _) in zip(intervals, intervals[1:]):
        assert end_current <= start_next, f"overlap detected: {intervals}"
