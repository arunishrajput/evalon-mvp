"""HTTP-level tests for `/chat`: availability gating, the queued-then-answered path, and access control.

Submissions/evaluations/embeddings are built directly via the ORM (as
`test_agents/conftest.py` does) rather than driven through the real
ingestion pipeline — that pipeline needs live GitHub/Ollama and is already
covered elsewhere; these tests are about `/chat`'s own HTTP contract.
"""

from __future__ import annotations

import uuid

from fakeredis import FakeAsyncRedis
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.llm_provider import FakeLLMProvider
from app.core.model_queue import ModelQueueManager
from app.core.security import create_access_token
from app.models.enums import HackathonStatus, SubmissionStatus, UserRole
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.repo_embedding import RepoEmbedding
from app.models.submission import Submission
from app.models.user import User


class _Embed768(FakeLLMProvider):
    """`FakeLLMProvider.embed()` is 32-dim; `repo_embeddings.embedding` is `vector(768)`."""

    async def embed(self, text: str) -> list[float]:
        return [0.01] * 768


def _auth(user_id: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def _fresh_model_queue() -> ModelQueueManager:
    return ModelQueueManager(redis_client=FakeAsyncRedis(), ollama_base_url="http://ollama.invalid:11434", embed_coexist=True)


async def _make_completed_submission(db_session: AsyncSession, *, with_embeddings: bool) -> tuple[Submission, User]:
    admin = User(email=f"admin-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.ADMIN)
    user = User(email=f"user-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add_all([admin, user])
    await db_session.flush()

    hackathon = Hackathon(title="Test Hackathon", admin_id=admin.id, status=HackathonStatus.ACTIVE)
    db_session.add(hackathon)
    await db_session.flush()

    submission = Submission(
        hackathon_id=hackathon.id, user_id=user.id, repo_url="https://github.com/example/demo",
        status=SubmissionStatus.COMPLETED,
    )
    db_session.add(submission)
    await db_session.flush()

    db_session.add(Evaluation(
        submission_id=submission.id, hackathon_id=hackathon.id,
        report={"summary": "Fine.", "scores": {"by_criterion": []}, "strengths": [], "weaknesses": [], "agent_results": []},
    ))
    if with_embeddings:
        db_session.add(RepoEmbedding(submission_id=submission.id, chunk_type="readme", chunk_content="x", embedding=[0.01] * 768))
    await db_session.flush()
    return submission, user


def _patch_chat_providers(monkeypatch, model_queue: ModelQueueManager) -> None:
    monkeypatch.setattr("app.api.v1.chat.get_llm_provider", lambda: _Embed768())
    monkeypatch.setattr("app.api.v1.chat.get_model_queue_manager", lambda: model_queue)


async def test_sessions_shows_preparing_state_without_embeddings(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
) -> None:
    submission, user = await _make_completed_submission(db_session, with_embeddings=False)
    _patch_chat_providers(monkeypatch, _fresh_model_queue())

    response = await client.post(f"/chat/{submission.id}/sessions", headers=_auth(user.id))
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert "being prepared" in body["reason"]


async def test_sessions_available_once_embeddings_exist(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
) -> None:
    submission, user = await _make_completed_submission(db_session, with_embeddings=True)
    _patch_chat_providers(monkeypatch, _fresh_model_queue())

    response = await client.post(f"/chat/{submission.id}/sessions", headers=_auth(user.id))
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["session_id"] is not None


async def test_only_the_submitter_can_open_their_mentor(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
) -> None:
    submission, _user = await _make_completed_submission(db_session, with_embeddings=True)
    other = User(email=f"other-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add(other)
    await db_session.flush()
    _patch_chat_providers(monkeypatch, _fresh_model_queue())

    response = await client.post(f"/chat/{submission.id}/sessions", headers=_auth(other.id))
    assert response.status_code == 403
    assert response.json()["error_code"] == "permission_denied"


async def test_message_queued_then_answered_when_model_is_busy(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
) -> None:
    """Gate item 1: a message sent while the model is busy shows queued, then is answered afterwards."""
    submission, user = await _make_completed_submission(db_session, with_embeddings=True)
    model_queue = _fresh_model_queue()
    _patch_chat_providers(monkeypatch, model_queue)

    session_response = await client.post(f"/chat/{submission.id}/sessions", headers=_auth(user.id))
    session_id = session_response.json()["session_id"]

    # chat.py imports this constant by value, so it must be patched on chat.py's own
    # namespace, not mentor.py's — a `from x import y` binds a separate name.
    monkeypatch.setattr("app.api.v1.chat.CHAT_LOCK_TIMEOUT_SECONDS", 0.3)

    async with model_queue.inference_lock("another_evaluation", priority=0, timeout=1.0):
        response = await client.post(
            f"/chat/{submission.id}/messages",
            params={"session_id": session_id},
            json={"message": "Why did I score lower on code quality?"},
            headers=_auth(user.id),
        )
        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "queued"
        user_message_id = body["user_message_id"]

    # Lock is free again now — polling should generate and persist the reply.
    pending = await client.get(
        f"/chat/{session_id}/pending", params={"message_id": user_message_id}, headers=_auth(user.id)
    )
    assert pending.status_code == 200
    pending_body = pending.json()
    assert pending_body["status"] == "ready"
    assert pending_body["reply"]["role"] == "assistant"
    assert pending_body["reply"]["content"]


async def test_pending_rejects_a_non_owner(client: AsyncClient, db_session: AsyncSession, monkeypatch) -> None:
    submission, user = await _make_completed_submission(db_session, with_embeddings=True)
    other = User(email=f"other2-{uuid.uuid4().hex[:8]}@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add(other)
    await db_session.flush()
    _patch_chat_providers(monkeypatch, _fresh_model_queue())

    session_response = await client.post(f"/chat/{submission.id}/sessions", headers=_auth(user.id))
    session_id = session_response.json()["session_id"]

    response = await client.get(
        f"/chat/{session_id}/pending", params={"message_id": str(uuid.uuid4())}, headers=_auth(other.id)
    )
    assert response.status_code == 404
