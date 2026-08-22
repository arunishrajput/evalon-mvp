"""`/chat` — the mentor chatbot. Lock choreography lives in `app/chatbot/mentor.py`; this file only
wires HTTP semantics (202 vs SSE) to it, per `02-ARCHITECTURE.md` §5.5.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_provider import LLMProviderProtocol, get_llm_provider
from app.chatbot.mentor import (
    CHAT_LOCK_PRIORITY,
    CHAT_LOCK_TIMEOUT_SECONDS,
    assemble_turn,
    check_availability,
    chunk_citations,
    stream_reply,
)
from app.core.exceptions import (
    ModelUnavailableError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.model_queue import get_model_queue_manager
from app.database import get_session
from app.dependencies import get_current_user
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.enums import ChatRole, UserRole
from app.models.hackathon import Hackathon
from app.models.repo_embedding import RepoEmbedding
from app.models.submission import Submission
from app.models.user import User
from app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageCreate,
    ChatMessageResponse,
    ChatPendingResponse,
    ChatQueuedResponse,
    ChatSessionResponse,
)

router = APIRouter(prefix="/chat", tags=["chat"])

SSE_HEADERS = {"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"}
_QUICK_RETRY_TIMEOUT_SECONDS = 3.0


async def _get_submission_or_404(session: AsyncSession, submission_id: uuid.UUID) -> Submission:
    submission = await session.get(Submission, submission_id)
    if submission is None:
        raise NotFoundError("Submission not found.")
    return submission


async def _require_submission_owner(
    submission_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Submission:
    """Only the participant who submitted can open or use their own mentor — a personal conversation."""
    submission = await _get_submission_or_404(session, submission_id)
    if submission.user_id != current_user.id:
        raise PermissionDeniedError("Only the submitter can use this mentor.")
    return submission


async def _require_history_access(
    submission_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Submission:
    """The submitter, the owning hackathon's organizer, or a global admin — P5 inspectability."""
    submission = await _get_submission_or_404(session, submission_id)
    if submission.user_id == current_user.id or current_user.role == UserRole.ADMIN:
        return submission
    hackathon = await session.get(Hackathon, submission.hackathon_id)
    if hackathon is not None and hackathon.admin_id == current_user.id:
        return submission
    raise PermissionDeniedError("You don't have access to this conversation.")


async def _require_session_owner(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ChatSession:
    chat_session = await session.get(ChatSession, session_id)
    if chat_session is None or chat_session.user_id != current_user.id:
        raise NotFoundError("Chat session not found.")
    return chat_session


@router.post("/{submission_id}/sessions", response_model=ChatSessionResponse)
async def create_or_get_session(
    submission: Annotated[Submission, Depends(_require_submission_owner)],
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ChatSessionResponse:
    """Availability is always a 200 body to render (§6 degradation matrix), never a raised error."""
    availability = await check_availability(session, submission)
    if not availability.available:
        return ChatSessionResponse(available=False, reason=availability.reason)

    chat_session = await session.scalar(
        select(ChatSession).where(
            ChatSession.submission_id == submission.id, ChatSession.user_id == current_user.id
        )
    )
    if chat_session is None:
        chat_session = ChatSession(
            user_id=current_user.id, submission_id=submission.id, hackathon_id=submission.hackathon_id
        )
        session.add(chat_session)
        await session.commit()
        await session.refresh(chat_session)

    return ChatSessionResponse(available=True, degraded_notice=availability.degraded_notice, session_id=chat_session.id)


async def _stream_and_persist(
    *,
    session: AsyncSession,
    chat_session: ChatSession,
    llm_provider: LLMProviderProtocol,
    system_prompt: str,
    prompt: str,
    chunks: list[RepoEmbedding],
    lock_cm: AbstractAsyncContextManager[None],
) -> AsyncIterator[str]:
    """Stream tokens over SSE, then persist the complete reply once the stream ends. Releases `lock_cm`."""
    full_text = ""
    try:
        async for token in stream_reply(llm_provider=llm_provider, system_prompt=system_prompt, user_message=prompt):
            full_text += token
            yield f"data: {json.dumps({'token': token, 'done': False})}\n\n"
    finally:
        await lock_cm.__aexit__(None, None, None)

    assistant_message = ChatMessage(
        session_id=chat_session.id, role=ChatRole.ASSISTANT, content=full_text, retrieved_chunks=chunk_citations(chunks)
    )
    session.add(assistant_message)
    chat_session.last_message_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(assistant_message)
    yield f"data: {json.dumps({'token': '', 'done': True, 'message_id': str(assistant_message.id)})}\n\n"


@router.post("/{submission_id}/messages", response_model=None)
async def send_message(
    body: ChatMessageCreate,
    submission: Annotated[Submission, Depends(_require_submission_owner)],
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    session_id: uuid.UUID,
) -> StreamingResponse | JSONResponse:
    """Stream the mentor's reply, or return HTTP 202 if the model doesn't free up within 30s."""
    chat_session = await session.get(ChatSession, session_id)
    if chat_session is None or chat_session.submission_id != submission.id or chat_session.user_id != current_user.id:
        raise NotFoundError("Chat session not found.")

    availability = await check_availability(session, submission)
    if not availability.available:
        raise PermissionDeniedError(availability.reason or "The mentor isn't available yet.")

    user_message = ChatMessage(session_id=chat_session.id, role=ChatRole.USER, content=body.message)
    session.add(user_message)
    await session.commit()
    await session.refresh(user_message)

    llm_provider = get_llm_provider()
    model_queue = get_model_queue_manager()
    system_prompt, prompt, chunks = await assemble_turn(
        session=session, submission=submission, user=current_user, chat_session=chat_session,
        user_message=body.message, llm_provider=llm_provider, model_queue=model_queue,
    )

    lock_cm = model_queue.inference_lock(
        f"mentor:{chat_session.id}", priority=CHAT_LOCK_PRIORITY, timeout=CHAT_LOCK_TIMEOUT_SECONDS
    )
    try:
        await lock_cm.__aenter__()
    except ModelUnavailableError:
        return JSONResponse(
            status_code=202,
            content=ChatQueuedResponse(
                message="The AI mentor is currently finishing another evaluation. Your message will be answered shortly.",
                retry_after=30,
                user_message_id=user_message.id,
            ).model_dump(mode="json"),
        )

    stream = _stream_and_persist(
        session=session, chat_session=chat_session, llm_provider=llm_provider,
        system_prompt=system_prompt, prompt=prompt, chunks=chunks, lock_cm=lock_cm,
    )
    return StreamingResponse(stream, media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/{submission_id}/history", response_model=ChatHistoryResponse)
async def get_history(
    submission: Annotated[Submission, Depends(_require_history_access)],
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ChatHistoryResponse:
    """The caller's own mentor conversation for this submission, oldest first."""
    chat_session = await session.scalar(
        select(ChatSession).where(
            ChatSession.submission_id == submission.id, ChatSession.user_id == submission.user_id
        )
    )
    if chat_session is None:
        return ChatHistoryResponse(messages=[])
    rows = await session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.created_at)
    )
    return ChatHistoryResponse(messages=[ChatMessageResponse.model_validate(m) for m in rows.all()])


@router.get("/{session_id}/pending", response_model=ChatPendingResponse)
async def get_pending(
    message_id: uuid.UUID,
    chat_session: Annotated[ChatSession, Depends(_require_session_owner)],
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ChatPendingResponse:
    """Polled after a 202. Checks for an already-answered reply, else makes one more quick attempt."""
    user_message = await session.get(ChatMessage, message_id)
    if user_message is None or user_message.session_id != chat_session.id:
        raise NotFoundError("Message not found.")

    existing = await session.scalar(
        select(ChatMessage)
        .where(ChatMessage.session_id == chat_session.id, ChatMessage.created_at > user_message.created_at)
        .order_by(ChatMessage.created_at)
        .limit(1)
    )
    if existing is not None:
        return ChatPendingResponse(status="ready", reply=ChatMessageResponse.model_validate(existing))

    submission = await session.get(Submission, chat_session.submission_id)
    llm_provider = get_llm_provider()
    model_queue = get_model_queue_manager()
    system_prompt, prompt, chunks = await assemble_turn(
        session=session, submission=submission, user=current_user, chat_session=chat_session,
        user_message=user_message.content, llm_provider=llm_provider, model_queue=model_queue,
    )
    try:
        async with model_queue.inference_lock(
            f"mentor:{chat_session.id}", priority=CHAT_LOCK_PRIORITY, timeout=_QUICK_RETRY_TIMEOUT_SECONDS
        ):
            full_text = await llm_provider.generate(prompt, system=system_prompt, json_mode=False)
    except ModelUnavailableError:
        return ChatPendingResponse(status="pending", retry_after=5)

    reply = ChatMessage(session_id=chat_session.id, role=ChatRole.ASSISTANT, content=full_text, retrieved_chunks=chunk_citations(chunks))
    session.add(reply)
    chat_session.last_message_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(reply)
    return ChatPendingResponse(status="ready", reply=ChatMessageResponse.model_validate(reply))
