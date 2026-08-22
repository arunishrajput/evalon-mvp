"""Lock choreography and availability checks for one mentor turn. `02-ARCHITECTURE.md` §5.5.

Embedding and inference use separate locks, acquired and released in
sequence, never held together. `embed_and_retrieve` only ever touches the
embedding lock — retrieval itself needs no model at all, since pgvector
searches vectors already on disk. The inference lock (P3, lowest priority)
is acquired by the caller (`app/api/v1/chat.py`), not here, because whether
the 30s timeout became an HTTP 202 or a live stream is a response-shaping
decision that has to happen before any SSE bytes go out.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_provider import LLMProviderProtocol
from app.chatbot.context import (
    build_conversation_history,
    build_evaluation_report_chunk,
    build_repo_summary_chunk,
    build_retrieved_chunks_text,
    build_system_prompt,
)
from app.core.model_queue import ModelQueueManager
from app.embedding.retriever import has_embeddings, retrieve_top_chunks
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.enums import SubmissionStatus
from app.models.evaluation import Evaluation
from app.models.repo_embedding import RepoEmbedding
from app.models.submission import Submission
from app.models.user import User

CHAT_LOCK_PRIORITY = 3  # P3, per 02-ARCHITECTURE.md §3 — the mentor yields to everything else.
CHAT_LOCK_TIMEOUT_SECONDS = 30.0


@dataclass
class MentorAvailability:
    """Whether the mentor can open for this submission, and why not if it can't."""

    available: bool
    reason: str | None = None
    degraded_notice: str | None = None


async def check_availability(session: AsyncSession, submission: Submission) -> MentorAvailability:
    """Evaluation must be complete and at least one embedding must exist before the mentor opens."""
    if submission.status != SubmissionStatus.COMPLETED:
        return MentorAvailability(available=False, reason="Your evaluation hasn't finished yet.")
    if not await has_embeddings(session, submission.id):
        return MentorAvailability(available=False, reason="Your mentor is being prepared. Check back soon.")
    degraded_notice = (
        "Your mentor has limited context due to a partial evaluation. It can still help you."
        if submission.degraded
        else None
    )
    return MentorAvailability(available=True, degraded_notice=degraded_notice)


async def embed_and_retrieve(
    *,
    session: AsyncSession,
    submission_id: uuid.UUID,
    query: str,
    llm_provider: LLMProviderProtocol,
    model_queue: ModelQueueManager,
) -> list[RepoEmbedding]:
    """Embed the query under the embedding lock (~200ms), release, then retrieve the top-5 chunks."""
    async with model_queue.embedding_lock(f"mentor_query:{submission_id}"):
        query_embedding = await llm_provider.embed(query)
    return await retrieve_top_chunks(session, submission_id, query_embedding)


async def stream_reply(
    *, llm_provider: LLMProviderProtocol, system_prompt: str, user_message: str
) -> AsyncIterator[str]:
    """Stream the mentor's reply token-by-token. Caller must already hold the inference lock."""
    async for token in llm_provider.generate_stream(user_message, system=system_prompt, timeout=90):
        yield token


async def assemble_turn(
    *,
    session: AsyncSession,
    submission: Submission,
    user: User,
    chat_session: ChatSession,
    user_message: str,
    llm_provider: LLMProviderProtocol,
    model_queue: ModelQueueManager,
) -> tuple[str, str, list[RepoEmbedding]]:
    """Embed+retrieve, then build the full system prompt and turn text for one message."""
    chunks = await embed_and_retrieve(
        session=session, submission_id=submission.id, query=user_message,
        llm_provider=llm_provider, model_queue=model_queue,
    )
    evaluation = await session.scalar(select(Evaluation).where(Evaluation.submission_id == submission.id))
    history_rows = await session.scalars(
        select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.created_at)
    )
    history_text = build_conversation_history(list(history_rows.all()))
    system_prompt = build_system_prompt(
        participant_name=user.full_name or "the participant",
        repo_summary_chunk=build_repo_summary_chunk(submission),
        evaluation_report_chunk=build_evaluation_report_chunk((evaluation.report if evaluation else None) or {}),
        retrieved_chunks=build_retrieved_chunks_text(chunks),
    )
    prompt = f"Conversation so far:\n{history_text}\n\nuser: {user_message}" if history_text else user_message
    return system_prompt, prompt, chunks


def chunk_citations(chunks: list[RepoEmbedding]) -> list[dict]:
    """Render retrieved chunks as the JSON `chat_messages.retrieved_chunks` needs — P5 inspectability."""
    return [{"id": str(c.id), "chunk_type": c.chunk_type, "content": c.chunk_content} for c in chunks]
