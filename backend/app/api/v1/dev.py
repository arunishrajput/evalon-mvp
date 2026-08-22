"""Dev-only endpoints for exercising the SSE transport before any real producer exists.

Every route here is guarded by `settings.debug` and 404s when it's off, so
none of this can leak into a non-debug deployment.
"""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.api.v1.stream import SSE_HEADERS, sse_event_stream
from app.config import Settings, get_settings
from app.core.events import get_event_bus
from app.jobs.queue import enqueue_demo_progress

router = APIRouter(prefix="/dev", tags=["dev"])


def _require_debug(settings: Annotated[Settings, Depends(get_settings)]) -> None:
    """Reject with a plain 404 when DEBUG is off — same as a route that doesn't exist."""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not Found")


@router.post("/emit/{channel}", dependencies=[Depends(_require_debug)])
async def emit_event(channel: str, request: Request) -> dict:
    """Publish an arbitrary event onto `channel`, for manual SSE testing.

    Body: `{"type": "<event_type>", ...arbitrary data fields}`. Reads the raw
    body via `Request.json()` rather than a Pydantic/`dict` param, since that
    doesn't require a `Content-Type: application/json` header — plain `curl
    -d` (no explicit content type) is how the phase's own gate calls this.
    """
    try:
        payload = await request.json()
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Invalid JSON body") from exc

    bus = get_event_bus()
    event_type = payload.get("type", "message")
    data = {key: value for key, value in payload.items() if key != "type"}
    return await bus.publish_event(channel, event_type, data)


@router.get("/stream/{channel}", dependencies=[Depends(_require_debug)])
async def dev_stream(channel: str) -> StreamingResponse:
    """Unauthenticated SSE stream for manual testing (no JWT needed)."""
    return StreamingResponse(sse_event_stream(channel), media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/trigger/{channel}", dependencies=[Depends(_require_debug)])
async def trigger_demo_job(channel: str) -> dict:
    """Enqueue the ARQ `demo_progress_job`, proving worker -> Redis -> API -> browser."""
    await enqueue_demo_progress(channel)
    return {"enqueued": True, "channel": channel}
