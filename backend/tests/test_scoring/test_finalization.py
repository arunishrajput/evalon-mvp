"""HTTP-level tests for `/rankings` and `/hackathons/{id}/finalize`: the finalization gate."""

from __future__ import annotations

import uuid
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import EvaluationStatus, SubmissionStatus, UserRole
from app.models.evaluation import Evaluation
from app.models.submission import Submission
from app.models.user import User


async def _register(client: AsyncClient, email: str, role: str = "participant") -> str:
    response = await client.post("/auth/register", json={"email": email, "password": "hunter2222", "role": role})
    return response.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_hackathon(client: AsyncClient, admin_token: str, title: str, **payload) -> str:
    response = await client.post("/hackathons", json={"title": title, **payload}, headers=_auth(admin_token))
    assert response.status_code == 201
    hackathon_id = response.json()["id"]
    activate = await client.patch(
        f"/hackathons/{hackathon_id}/status", json={"status": "active"}, headers=_auth(admin_token)
    )
    assert activate.status_code == 200
    return hackathon_id


async def _add_completed_submission(
    db_session: AsyncSession, hackathon_id: str, user_id: str, *, final_score: float
) -> None:
    submission = Submission(
        hackathon_id=uuid.UUID(hackathon_id), user_id=uuid.UUID(user_id),
        repo_url=f"https://github.com/example/{uuid.uuid4().hex[:8]}", status=SubmissionStatus.COMPLETED,
    )
    db_session.add(submission)
    await db_session.flush()
    db_session.add(Evaluation(
        submission_id=submission.id, hackathon_id=uuid.UUID(hackathon_id),
        status=EvaluationStatus.COMPLETED, final_score=Decimal(str(final_score)),
    ))
    await db_session.commit()


async def test_finalize_blocked_while_a_submission_is_still_evaluating(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    owner_token = await _register(client, "finalize-owner-unsettled@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Unsettled Hackathon")

    participant = User(email="unsettled-participant@example.com", hashed_password="x", role=UserRole.PARTICIPANT)
    db_session.add(participant)
    await db_session.flush()
    db_session.add(Submission(
        hackathon_id=uuid.UUID(hackathon_id), user_id=participant.id,
        repo_url="https://github.com/example/still-going", status=SubmissionStatus.EVALUATING,
    ))
    await db_session.commit()

    response = await client.post(f"/hackathons/{hackathon_id}/finalize", headers=_auth(owner_token))
    assert response.status_code == 400
    assert response.json()["error_code"] == "hackathon_not_ready_to_finalize"


async def test_participant_403_before_finalize_and_200_after(client: AsyncClient, db_session: AsyncSession) -> None:
    owner_token = await _register(client, "finalize-owner-gate@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Gated Hackathon")

    participant_token = await _register(client, "gated-participant@example.com", role="participant")
    me = await client.get("/auth/me", headers=_auth(participant_token))
    participant_id = me.json()["id"]
    await _add_completed_submission(db_session, hackathon_id, participant_id, final_score=75.0)

    before = await client.get(f"/rankings/{hackathon_id}", headers=_auth(participant_token))
    assert before.status_code == 403
    assert before.json()["error_code"] == "permission_denied"

    owner_view = await client.get(f"/rankings/{hackathon_id}", headers=_auth(owner_token))
    assert owner_view.status_code == 200  # the organizer can always see it

    finalize = await client.post(f"/hackathons/{hackathon_id}/finalize", headers=_auth(owner_token))
    assert finalize.status_code == 200
    assert all(r["finalized"] for r in finalize.json())

    after = await client.get(f"/rankings/{hackathon_id}", headers=_auth(participant_token))
    assert after.status_code == 200
    assert after.json()[0]["finalized"] is True

    me_ranking = await client.get(f"/rankings/{hackathon_id}/me", headers=_auth(participant_token))
    assert me_ranking.status_code == 200
    assert me_ranking.json()["normalized_score"] == 75.0

    second_finalize = await client.post(f"/hackathons/{hackathon_id}/finalize", headers=_auth(owner_token))
    assert second_finalize.status_code == 400


async def test_show_rankings_before_finalization_opts_out_of_the_gate(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    owner_token = await _register(client, "finalize-owner-open@example.com", role="admin")
    response = await client.post(
        "/hackathons", json={"title": "Open Hackathon", "settings": {"show_rankings_before_finalization": True}},
        headers=_auth(owner_token),
    )
    hackathon_id = response.json()["id"]

    participant_token = await _register(client, "open-participant@example.com", role="participant")
    me = await client.get("/auth/me", headers=_auth(participant_token))
    await _add_completed_submission(db_session, hackathon_id, me.json()["id"], final_score=60.0)

    before = await client.get(f"/rankings/{hackathon_id}", headers=_auth(participant_token))
    assert before.status_code == 200
