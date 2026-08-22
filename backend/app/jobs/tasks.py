"""ARQ job functions, registered on `WorkerSettings.functions` in `worker.py`."""

from __future__ import annotations

import asyncio

import structlog

from app.core.events import get_event_bus

logger = structlog.get_logger("evalon")

_DEMO_PROGRESS_EVENTS: tuple[dict, ...] = (
    {"stage": "cloning", "message": "Cloning repository (demo)", "progress_pct": 25, "degraded": False},
    {"stage": "analyzing", "message": "Running static analysis (demo)", "progress_pct": 60, "degraded": False},
    {"stage": "aggregating", "message": "Aggregating results (demo)", "progress_pct": 100, "degraded": False},
)


# TODO(evalon): dev-only proof of the worker -> Redis -> API -> browser transport.
# Replace with real pipeline jobs (ingest_repository, run_evaluation_pipeline, ...)
# in Phase 6+; see FUTURE_SCOPE.md.
async def demo_progress_job(ctx: dict, channel: str) -> None:
    """Publish three `progress` events on `channel`, proving the SSE transport end to end."""
    bus = get_event_bus()
    logger.info("demo_progress_job_started", channel=channel)
    for data in _DEMO_PROGRESS_EVENTS:
        await bus.publish_event(channel, "progress", dict(data))
        await asyncio.sleep(1)
    logger.info("demo_progress_job_finished", channel=channel)
