"""Pydantic v2 schemas for `/chat` — the mentor chatbot."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ChatRole


class ChatSessionResponse(BaseModel):
    """Always 200 — availability is a state to render, never an error (§6 degradation matrix)."""

    available: bool
    reason: str | None = None
    degraded_notice: str | None = None
    session_id: uuid.UUID | None = None


class ChatMessageCreate(BaseModel):
    """A participant's outgoing chat message."""

    message: str = Field(min_length=1, max_length=4000)


class ChatMessageResponse(BaseModel):
    """One persisted turn."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    role: ChatRole
    content: str
    retrieved_chunks: list | None
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    """The last 10 turns of a session, oldest first."""

    messages: list[ChatMessageResponse]


class ChatQueuedResponse(BaseModel):
    """HTTP 202 body when the inference lock isn't free within the initial wait."""

    status: Literal["queued"] = "queued"
    message: str
    retry_after: int
    user_message_id: uuid.UUID


class ChatPendingResponse(BaseModel):
    """Polled after a 202 — `ready` once the assistant's reply lands."""

    status: Literal["pending", "ready"]
    reply: ChatMessageResponse | None = None
    retry_after: int | None = None
