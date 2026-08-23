"""HTTP-level tests for `/rankings` and `/hackathons/{id}/finalize`: the finalization gate."""

from __future__ import annotations

import uuid
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import EvaluationStatus, SubmissionStatus, UserRole
from app.models.evaluation import Evaluation
from app.models.ranking import Ranking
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


async def _add_ranked_submission(
    db_session: AsyncSession, hackathon_id: str, user_id: str, *, final_score: float, rank: int, pool_size: int
) -> str:
    """Like `_add_completed_submission`, plus the `Ranking` row a real evaluation/finalize run would leave —
    reorder/reset operate on existing rankings, which `_add_completed_submission` alone never creates."""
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
    percentile = round((pool_size - rank) / pool_size * 100, 2)
    db_session.add(Ranking(
        hackathon_id=uuid.UUID(hackathon_id), submission_id=submission.id,
        rank=rank, percentile=Decimal(str(percentile)), normalized_score=Decimal(str(final_score)),
        computed_rank=rank, computed_percentile=Decimal(str(percentile)),
    ))
    await db_session.commit()
    return str(submission.id)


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


async def test_reorder_swaps_ranks_and_marks_manual_override(client: AsyncClient, db_session: AsyncSession) -> None:
    owner_token = await _register(client, "reorder-owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Reorder Hackathon")

    ids = []
    for i, score in enumerate([90.0, 80.0, 70.0], start=1):
        p_token = await _register(client, f"reorder-p{i}@example.com")
        p_id = (await client.get("/auth/me", headers=_auth(p_token))).json()["id"]
        ids.append(await _add_ranked_submission(db_session, hackathon_id, p_id, final_score=score, rank=i, pool_size=3))

    first, second, third = ids  # currently ranked 1, 2, 3 by score

    # Flip 2nd and 3rd place — a human overriding the algorithm's ordering.
    new_order = [first, third, second]
    response = await client.patch(
        f"/hackathons/{hackathon_id}/rankings/reorder", json={"submission_ids": new_order}, headers=_auth(owner_token)
    )
    assert response.status_code == 200
    by_submission = {r["submission_id"]: r for r in response.json()}

    assert by_submission[first]["rank"] == 1
    assert by_submission[third]["rank"] == 2
    assert by_submission[second]["rank"] == 3
    assert all(r["manual_override"] for r in by_submission.values())
    assert all(r["overridden_at"] is not None for r in by_submission.values())
    # computed_rank still reflects the original algorithmic order, untouched by the override.
    assert by_submission[second]["computed_rank"] == 2
    assert by_submission[third]["computed_rank"] == 3


async def test_reorder_rejects_a_submission_set_that_doesnt_match(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    owner_token = await _register(client, "reorder-mismatch-owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Mismatch Hackathon")
    p_token = await _register(client, "reorder-mismatch-p@example.com")
    p_id = (await client.get("/auth/me", headers=_auth(p_token))).json()["id"]
    await _add_ranked_submission(db_session, hackathon_id, p_id, final_score=50.0, rank=1, pool_size=1)

    response = await client.patch(
        f"/hackathons/{hackathon_id}/rankings/reorder",
        json={"submission_ids": [str(uuid.uuid4())]}, headers=_auth(owner_token),
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_ranking_reorder"


async def test_reorder_blocked_after_finalize(client: AsyncClient, db_session: AsyncSession) -> None:
    owner_token = await _register(client, "reorder-finalized-owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Already Finalized Hackathon")
    p_token = await _register(client, "reorder-finalized-p@example.com")
    p_id = (await client.get("/auth/me", headers=_auth(p_token))).json()["id"]
    sub_id = await _add_ranked_submission(db_session, hackathon_id, p_id, final_score=55.0, rank=1, pool_size=1)

    finalize = await client.post(f"/hackathons/{hackathon_id}/finalize", headers=_auth(owner_token))
    assert finalize.status_code == 200

    response = await client.patch(
        f"/hackathons/{hackathon_id}/rankings/reorder", json={"submission_ids": [sub_id]}, headers=_auth(owner_token)
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "rankings_already_finalized"


async def test_participant_cannot_reorder(client: AsyncClient, db_session: AsyncSession) -> None:
    owner_token = await _register(client, "reorder-perm-owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Permission Hackathon")
    p_token = await _register(client, "reorder-perm-p@example.com")
    p_id = (await client.get("/auth/me", headers=_auth(p_token))).json()["id"]
    sub_id = await _add_ranked_submission(db_session, hackathon_id, p_id, final_score=55.0, rank=1, pool_size=1)

    response = await client.patch(
        f"/hackathons/{hackathon_id}/rankings/reorder", json={"submission_ids": [sub_id]}, headers=_auth(p_token)
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "permission_denied"


async def test_finalize_publishes_manual_override_instead_of_recomputing_over_it(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    owner_token = await _register(client, "reorder-finalize-owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Reorder Then Finalize Hackathon")

    ids = []
    for i, score in enumerate([90.0, 80.0], start=1):
        p_token = await _register(client, f"reorder-finalize-p{i}@example.com")
        p_id = (await client.get("/auth/me", headers=_auth(p_token))).json()["id"]
        ids.append(await _add_ranked_submission(db_session, hackathon_id, p_id, final_score=score, rank=i, pool_size=2))

    higher_score_sub, lower_score_sub = ids

    # Manually flip the algorithmically-correct order (e.g. a plagiarism call, a judge's tiebreak).
    reorder = await client.patch(
        f"/hackathons/{hackathon_id}/rankings/reorder",
        json={"submission_ids": [lower_score_sub, higher_score_sub]}, headers=_auth(owner_token),
    )
    assert reorder.status_code == 200

    finalize = await client.post(f"/hackathons/{hackathon_id}/finalize", headers=_auth(owner_token))
    assert finalize.status_code == 200
    by_submission = {r["submission_id"]: r for r in finalize.json()}

    # The published rank still reflects the human override, not a silent recompute over it.
    assert by_submission[lower_score_sub]["rank"] == 1
    assert by_submission[higher_score_sub]["rank"] == 2
    assert by_submission[lower_score_sub]["manual_override"] is True
    # computed_rank refreshes to the algorithm's real answer, kept visible for audit.
    assert by_submission[lower_score_sub]["computed_rank"] == 2
    assert by_submission[higher_score_sub]["computed_rank"] == 1


async def test_reset_order_restores_computed_rank(client: AsyncClient, db_session: AsyncSession) -> None:
    owner_token = await _register(client, "reset-owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token, "Reset Hackathon")

    ids = []
    for i, score in enumerate([90.0, 80.0], start=1):
        p_token = await _register(client, f"reset-p{i}@example.com")
        p_id = (await client.get("/auth/me", headers=_auth(p_token))).json()["id"]
        ids.append(await _add_ranked_submission(db_session, hackathon_id, p_id, final_score=score, rank=i, pool_size=2))

    first, second = ids
    reorder = await client.patch(
        f"/hackathons/{hackathon_id}/rankings/reorder",
        json={"submission_ids": [second, first]}, headers=_auth(owner_token),
    )
    assert reorder.status_code == 200

    reset = await client.post(f"/hackathons/{hackathon_id}/rankings/reset-order", headers=_auth(owner_token))
    assert reset.status_code == 200
    by_submission = {r["submission_id"]: r for r in reset.json()}

    assert by_submission[first]["rank"] == by_submission[first]["computed_rank"] == 1
    assert by_submission[second]["rank"] == by_submission[second]["computed_rank"] == 2
    assert all(r["manual_override"] is False for r in by_submission.values())
