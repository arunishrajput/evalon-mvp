"""`app/embedding/embedder.py` + `retriever.py`, against the real pgvector column.

`FakeLLMProvider.embed()` returns 32-dim vectors (fine elsewhere, since it's
never persisted to `repo_embeddings`, whose column is `vector(768)` and
enforces that dimension server-side) — a local 768-dim stub stands in here.
"""

from __future__ import annotations

import uuid

from fakeredis import FakeAsyncRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.model_queue import ModelQueueManager
from app.embedding.chunker import Chunk
from app.embedding.embedder import generate_and_store_embeddings
from app.embedding.retriever import has_embeddings, retrieve_top_chunks
from app.models.enums import SubmissionStatus, UserRole
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.models.user import User


class _StubEmbedProvider:
    """Deterministic 768-dim embeddings, distinguishable by the text's first word."""

    async def embed(self, text: str) -> list[float]:
        seed = float(sum(text.encode())) % 97
        return [(seed + i) / 1000.0 for i in range(768)]


def _fresh_model_queue() -> ModelQueueManager:
    return ModelQueueManager(redis_client=FakeAsyncRedis(), ollama_base_url="http://ollama.invalid:11434", embed_coexist=True)


async def _make_submission(db_session: AsyncSession, hackathon: Hackathon) -> Submission:
    user = User(email=f"user-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add(user)
    await db_session.flush()
    submission = Submission(
        hackathon_id=hackathon.id, user_id=user.id, repo_url="https://github.com/example/demo",
        status=SubmissionStatus.COMPLETED,
    )
    db_session.add(submission)
    await db_session.flush()
    return submission


async def test_generate_and_store_embeddings_persists_rows(db_session: AsyncSession, hackathon: Hackathon) -> None:
    submission = await _make_submission(db_session, hackathon)
    chunks = [Chunk(chunk_type="readme", content="A readme.", metadata={})]

    stored = await generate_and_store_embeddings(
        session=db_session, submission_id=submission.id, chunks=chunks,
        llm_provider=_StubEmbedProvider(), model_queue=_fresh_model_queue(),
    )

    assert stored == 1
    assert await has_embeddings(db_session, submission.id) is True


async def test_generate_and_store_embeddings_skips_on_lock_timeout(db_session: AsyncSession, hackathon: Hackathon) -> None:
    submission = await _make_submission(db_session, hackathon)
    chunks = [Chunk(chunk_type="readme", content="A readme.", metadata={})]
    model_queue = _fresh_model_queue()

    async with model_queue.embedding_lock("someone_else"):
        stored = await generate_and_store_embeddings(
            session=db_session, submission_id=submission.id, chunks=chunks,
            llm_provider=_StubEmbedProvider(), model_queue=model_queue, lock_timeout=0.2,
        )

    assert stored == 0
    assert await has_embeddings(db_session, submission.id) is False


async def test_no_chunks_is_a_noop(db_session: AsyncSession, hackathon: Hackathon) -> None:
    submission = await _make_submission(db_session, hackathon)
    stored = await generate_and_store_embeddings(
        session=db_session, submission_id=submission.id, chunks=[],
        llm_provider=_StubEmbedProvider(), model_queue=_fresh_model_queue(),
    )
    assert stored == 0


async def test_retrieval_never_crosses_submission_boundary(db_session: AsyncSession, hackathon: Hackathon) -> None:
    """The gate's explicit requirement: a participant cannot retrieve another submission's chunks."""
    submission_a = await _make_submission(db_session, hackathon)
    submission_b = await _make_submission(db_session, hackathon)
    model_queue = _fresh_model_queue()

    await generate_and_store_embeddings(
        session=db_session, submission_id=submission_a.id,
        chunks=[Chunk(chunk_type="readme", content="Submission A's private project notes.", metadata={})],
        llm_provider=_StubEmbedProvider(), model_queue=model_queue,
    )
    await generate_and_store_embeddings(
        session=db_session, submission_id=submission_b.id,
        chunks=[Chunk(chunk_type="readme", content="Submission A's private project notes.", metadata={})],  # identical text
        llm_provider=_StubEmbedProvider(), model_queue=model_queue,
    )

    query_vector = (await _StubEmbedProvider().embed("Submission A's private project notes."))
    results = await retrieve_top_chunks(db_session, submission_a.id, query_vector, k=10)

    assert len(results) == 1
    assert all(r.submission_id == submission_a.id for r in results)


async def test_has_embeddings_false_before_any_generated(db_session: AsyncSession, hackathon: Hackathon) -> None:
    submission = await _make_submission(db_session, hackathon)
    assert await has_embeddings(db_session, submission.id) is False
