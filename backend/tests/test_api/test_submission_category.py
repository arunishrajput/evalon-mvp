"""Tests for `PATCH /submissions/{id}/category`: organizer-only override."""

from __future__ import annotations

import uuid

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.submission import Submission


async def _register(client: AsyncClient, email: str, role: str = "participant") -> tuple[str, str]:
    response = await client.post("/auth/register", json={"email": email, "password": "hunter2222", "role": role})
    body = response.json()
    return body["access_token"], body["user"]["id"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_hackathon(client: AsyncClient, admin_token: str) -> str:
    response = await client.post("/hackathons", json={"title": "Category Test Hackathon"}, headers=_auth(admin_token))
    assert response.status_code == 201
    return response.json()["id"]


async def _seed_submission(db_session: AsyncSession, *, hackathon_id: str, user_id: str) -> str:
    submission = Submission(
        hackathon_id=uuid.UUID(hackathon_id),
        user_id=uuid.UUID(user_id),
        repo_url="https://github.com/example/repo",
    )
    db_session.add(submission)
    await db_session.commit()
    await db_session.refresh(submission)
    return str(submission.id)


async def test_organizer_can_override_category(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token, _ = await _register(client, "category_owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, admin_token)
    _, participant_id = await _register(client, "category_participant@example.com", role="participant")
    submission_id = await _seed_submission(db_session, hackathon_id=hackathon_id, user_id=participant_id)

    response = await client.patch(
        f"/submissions/{submission_id}/category", json={"category": "blockchain"}, headers=_auth(admin_token)
    )
    assert response.status_code == 200
    assert response.json()["category"] == "blockchain"


async def test_submitter_cannot_override_own_category(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token, _ = await _register(client, "category_owner2@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, admin_token)
    participant_token, participant_id = await _register(client, "category_self@example.com", role="participant")
    submission_id = await _seed_submission(db_session, hackathon_id=hackathon_id, user_id=participant_id)

    response = await client.patch(
        f"/submissions/{submission_id}/category", json={"category": "ai_ml"}, headers=_auth(participant_token)
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "permission_denied"


async def test_unrelated_user_cannot_override_category(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token, _ = await _register(client, "category_owner3@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, admin_token)
    _, participant_id = await _register(client, "category_target@example.com", role="participant")
    submission_id = await _seed_submission(db_session, hackathon_id=hackathon_id, user_id=participant_id)
    other_token, _ = await _register(client, "category_other@example.com", role="participant")

    response = await client.patch(
        f"/submissions/{submission_id}/category", json={"category": "ai_ml"}, headers=_auth(other_token)
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "permission_denied"
