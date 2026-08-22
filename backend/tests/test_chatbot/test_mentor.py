"""`app/chatbot/mentor.py`: availability gating and prompt grounding."""

from __future__ import annotations

from fakeredis import FakeAsyncRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.chatbot.mentor import assemble_turn, check_availability, embed_and_retrieve
from app.core.model_queue import ModelQueueManager
from app.models.chat_session import ChatSession
from app.models.enums import SubmissionStatus
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.repo_embedding import RepoEmbedding
from app.models.submission import Submission
from app.models.user import User


class _StubEmbedProvider:
    async def embed(self, text: str) -> list[float]:
        return [0.01] * 768


def _fresh_model_queue() -> ModelQueueManager:
    return ModelQueueManager(redis_client=FakeAsyncRedis(), ollama_base_url="http://ollama.invalid:11434", embed_coexist=True)


async def test_unavailable_before_evaluation_completes(db_session: AsyncSession, submission: Submission) -> None:
    submission.status = SubmissionStatus.EVALUATING
    availability = await check_availability(db_session, submission)
    assert availability.available is False
    assert "hasn't finished" in availability.reason


async def test_unavailable_without_embeddings(db_session: AsyncSession, submission: Submission) -> None:
    submission.status = SubmissionStatus.COMPLETED
    availability = await check_availability(db_session, submission)
    assert availability.available is False
    assert "being prepared" in availability.reason


async def test_available_once_embeddings_exist(db_session: AsyncSession, submission: Submission) -> None:
    submission.status = SubmissionStatus.COMPLETED
    db_session.add(RepoEmbedding(submission_id=submission.id, chunk_type="readme", chunk_content="x", embedding=[0.0] * 768))
    await db_session.flush()

    availability = await check_availability(db_session, submission)
    assert availability.available is True
    assert availability.degraded_notice is None


async def test_degraded_submission_gets_a_limited_context_notice(db_session: AsyncSession, submission: Submission) -> None:
    submission.status = SubmissionStatus.COMPLETED
    submission.degraded = True
    db_session.add(RepoEmbedding(submission_id=submission.id, chunk_type="readme", chunk_content="x", embedding=[0.0] * 768))
    await db_session.flush()

    availability = await check_availability(db_session, submission)
    assert availability.available is True
    assert "limited context" in availability.degraded_notice


async def test_embed_and_retrieve_releases_the_lock_afterward(db_session: AsyncSession, submission: Submission) -> None:
    model_queue = _fresh_model_queue()
    db_session.add(RepoEmbedding(submission_id=submission.id, chunk_type="readme", chunk_content="hello", embedding=[0.01] * 768))
    await db_session.flush()

    chunks = await embed_and_retrieve(
        session=db_session, submission_id=submission.id, query="hello",
        llm_provider=_StubEmbedProvider(), model_queue=model_queue,
    )
    assert len(chunks) == 1

    # If the lock weren't released, this second acquire would hang until timeout.
    async with model_queue.embedding_lock("next_caller", timeout=1.0):
        pass


async def test_assemble_turn_grounds_the_prompt_in_actual_findings(
    db_session: AsyncSession, hackathon: Hackathon, submission: Submission
) -> None:
    """Proxy for gate item 3: the mentor's prompt must contain the participant's real findings, not filler."""
    user = await db_session.get(User, submission.user_id)
    submission.status = SubmissionStatus.COMPLETED
    submission.repo_description = "A task tracker built with FastAPI."

    evaluation = Evaluation(
        submission_id=submission.id, hackathon_id=hackathon.id,
        report={
            "summary": "Solid submission.",
            "scores": {"by_criterion": [{"criterion": "Code Quality", "score": 62.0}]},
            "strengths": ["Clear module boundaries"],
            "weaknesses": ["13 of 638 functions exceed complexity threshold 10"],
        },
    )
    db_session.add(evaluation)
    db_session.add(RepoEmbedding(submission_id=submission.id, chunk_type="agent_finding", chunk_content="Complexity is the main risk area.", embedding=[0.01] * 768))
    chat_session = ChatSession(user_id=user.id, submission_id=submission.id, hackathon_id=hackathon.id)
    db_session.add(chat_session)
    await db_session.flush()

    system_prompt, prompt, chunks = await assemble_turn(
        session=db_session, submission=submission, user=user, chat_session=chat_session,
        user_message="Why did I score lower on code quality?",
        llm_provider=_StubEmbedProvider(), model_queue=_fresh_model_queue(),
    )

    assert "A task tracker built with FastAPI." in system_prompt
    assert "13 of 638 functions exceed complexity threshold 10" in system_prompt
    assert "Complexity is the main risk area." in system_prompt
    assert prompt == "Why did I score lower on code quality?"
    assert len(chunks) == 1
