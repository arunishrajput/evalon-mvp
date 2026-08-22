"""SSE transport: the real progress endpoint, plus the frame formatter shared with `dev.py`.

`EventSource` cannot set an `Authorization` header, so auth travels as
`?token=`, decoded with the same JWT logic as every other route
(`decode_token_from_query`, staged in Phase 4 for exactly this). Auth
failures are rejected *inside* the stream body — an `EventSource` client has
no way to read a bare 401's body.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import uuid
from collections.abc import AsyncIterator

import structlog
from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.core.events import TERMINAL_EVENT_TYPES, get_event_bus
from app.core.exceptions import InvalidCredentialsError, NotFoundError, PermissionDeniedError
from app.core.security import decode_token_from_query
from app.database import async_session_factory
from app.models.enums import UserRole
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.models.user import User

logger = structlog.get_logger("evalon")

router = APIRouter(prefix="/submissions", tags=["stream"])

_HEARTBEAT_SECONDS = 15.0

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def format_sse(envelope: dict) -> str:
    """Render an event envelope as a single SSE frame, `id:` set to its `seq`."""
    seq = envelope["data"].get("seq", "")
    return f"id: {seq}\nevent: {envelope['event']}\ndata: {json.dumps(envelope['data'])}\n\n"


async def sse_event_stream(channel: str) -> AsyncIterator[str]:
    """Replay the buffered timeline, then stream live events with a 15s heartbeat.

    Closes cleanly after a terminal event (`completed`, `degraded`, `failed`).
    """
    bus = get_event_bus()
    queue: asyncio.Queue[dict] = asyncio.Queue()

    async def _pump() -> None:
        async for envelope in bus.subscribe(channel):
            await queue.put(envelope)

    pump_task = asyncio.create_task(_pump())
    try:
        while True:
            try:
                envelope = await asyncio.wait_for(queue.get(), timeout=_HEARTBEAT_SECONDS)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            yield format_sse(envelope)
            if envelope["event"] in TERMINAL_EVENT_TYPES:
                break
    finally:
        pump_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await pump_task


async def _require_stream_access(submission_id: str, user_id: uuid.UUID) -> None:
    """The submitter, the owning hackathon's organizer, or a global admin — else raises."""
    async with async_session_factory() as session:
        try:
            submission_uuid = uuid.UUID(submission_id)
        except ValueError as exc:
            raise NotFoundError("Submission not found.") from exc
        submission = await session.get(Submission, submission_uuid)
        if submission is None:
            raise NotFoundError("Submission not found.")
        if submission.user_id == user_id:
            return
        user = await session.get(User, user_id)
        if user is not None and user.role == UserRole.ADMIN:
            return
        hackathon = await session.get(Hackathon, submission.hackathon_id)
        if hackathon is not None and hackathon.admin_id == user_id:
            return
        raise PermissionDeniedError("You don't have access to this submission.")


@router.get("/{submission_id}/status")
async def submission_status_stream(
    submission_id: str, token: str | None = Query(default=None)
) -> StreamingResponse:
    """Stream progress events for a submission's evaluation pipeline."""
    channel = f"evalon:progress:{submission_id}"

    async def _generator() -> AsyncIterator[str]:
        try:
            user_id = decode_token_from_query(token)
            await _require_stream_access(submission_id, user_id)
        except InvalidCredentialsError as exc:
            yield format_sse({"event": "error", "data": {"message": exc.message, "seq": 0}})
            return
        except (NotFoundError, PermissionDeniedError) as exc:
            yield format_sse({"event": "error", "data": {"message": exc.message, "seq": 0}})
            return
        async for chunk in sse_event_stream(channel):
            yield chunk

    return StreamingResponse(_generator(), media_type="text/event-stream", headers=SSE_HEADERS)
