"""Tests for `/hackathons`: authorization, status transitions, criteria weights, join."""

from __future__ import annotations

from httpx import AsyncClient


async def _register(client: AsyncClient, email: str, role: str = "participant") -> str:
    response = await client.post(
        "/auth/register", json={"email": email, "password": "hunter2222", "role": role}
    )
    return response.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_hackathon(client: AsyncClient, admin_token: str, title: str = "Test Hackathon") -> str:
    response = await client.post("/hackathons", json={"title": title}, headers=_auth(admin_token))
    assert response.status_code == 201
    return response.json()["id"]


async def test_participant_blocked_from_creating_hackathon(client: AsyncClient) -> None:
    token = await _register(client, "participant@example.com", role="participant")
    response = await client.post("/hackathons", json={"title": "Should Fail"}, headers=_auth(token))
    assert response.status_code == 403
    assert response.json()["error_code"] == "permission_denied"


async def test_non_owner_blocked_from_editing(client: AsyncClient) -> None:
    owner_token = await _register(client, "owner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)

    other_token = await _register(client, "other_participant@example.com", role="participant")
    response = await client.patch(
        f"/hackathons/{hackathon_id}", json={"title": "Hijacked"}, headers=_auth(other_token)
    )
    assert response.status_code == 403
    assert response.json()["error_code"] == "permission_denied"


async def test_criteria_weight_sum_rejected_with_actual_sum_in_message(client: AsyncClient) -> None:
    owner_token = await _register(client, "weightowner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)

    response = await client.put(
        f"/hackathons/{hackathon_id}/criteria",
        json={"criteria": [{"name": "Code Quality", "weight": 0.5}, {"name": "Innovation", "weight": 0.3}]},
        headers=_auth(owner_token),
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_criteria_weights"
    assert "0.800" in response.json()["detail"]


async def test_criteria_weight_sum_accepted_at_one(client: AsyncClient) -> None:
    owner_token = await _register(client, "goodweights@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)

    response = await client.put(
        f"/hackathons/{hackathon_id}/criteria",
        json={
            "criteria": [
                {"name": "Code Quality", "weight": 0.4},
                {"name": "Innovation", "weight": 0.35},
                {"name": "Understanding", "weight": 0.25},
            ]
        },
        headers=_auth(owner_token),
    )
    assert response.status_code == 200
    assert len(response.json()) == 3


async def test_invalid_status_transition_rejected(client: AsyncClient) -> None:
    owner_token = await _register(client, "statusowner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)

    response = await client.patch(
        f"/hackathons/{hackathon_id}/status", json={"status": "finalized"}, headers=_auth(owner_token)
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_status_transition"
    assert "draft" in response.json()["detail"]
    assert "finalized" in response.json()["detail"]


async def test_valid_status_transition_accepted(client: AsyncClient) -> None:
    owner_token = await _register(client, "validstatus@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)

    response = await client.patch(
        f"/hackathons/{hackathon_id}/status", json={"status": "active"}, headers=_auth(owner_token)
    )
    assert response.status_code == 200
    assert response.json()["status"] == "active"


async def test_double_join_returns_409(client: AsyncClient) -> None:
    owner_token = await _register(client, "joinowner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)
    participant_token = await _register(client, "joiner@example.com", role="participant")

    first = await client.post(f"/hackathons/{hackathon_id}/join", headers=_auth(participant_token))
    assert first.status_code == 201

    second = await client.post(f"/hackathons/{hackathon_id}/join", headers=_auth(participant_token))
    assert second.status_code == 409
    assert second.json()["error_code"] == "already_joined"


async def test_get_nonexistent_hackathon_returns_404(client: AsyncClient) -> None:
    token = await _register(client, "notfound@example.com")
    response = await client.get(
        "/hackathons/00000000-0000-0000-0000-000000000000", headers=_auth(token)
    )
    assert response.status_code == 404
    assert response.json()["error_code"] == "not_found"


async def test_admin_hackathons_requires_admin(client: AsyncClient) -> None:
    token = await _register(client, "notadmin@example.com", role="participant")
    response = await client.get("/admin/hackathons", headers=_auth(token))
    assert response.status_code == 403


async def test_delete_hackathon_with_criteria_cascades_cleanly(client: AsyncClient) -> None:
    """Regression test: deleting a hackathon with criteria attached used to 500
    (SQLAlchemy tried to null the NOT NULL `criteria.hackathon_id` FK instead of
    letting the DB's own ON DELETE CASCADE run) — see FUTURE_SCOPE.md."""
    owner_token = await _register(client, "deleteowner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)

    put_response = await client.put(
        f"/hackathons/{hackathon_id}/criteria",
        json={"criteria": [{"name": "Code Quality", "weight": 1.0}]},
        headers=_auth(owner_token),
    )
    assert put_response.status_code == 200

    delete_response = await client.delete(f"/hackathons/{hackathon_id}", headers=_auth(owner_token))
    assert delete_response.status_code == 204

    get_response = await client.get(f"/hackathons/{hackathon_id}", headers=_auth(owner_token))
    assert get_response.status_code == 404


async def test_get_my_hackathon_status_before_and_after_join(client: AsyncClient) -> None:
    owner_token = await _register(client, "mestatusowner@example.com", role="admin")
    hackathon_id = await _create_hackathon(client, owner_token)
    participant_token = await _register(client, "mestatusjoiner@example.com", role="participant")

    before = await client.get(f"/hackathons/{hackathon_id}/me", headers=_auth(participant_token))
    assert before.status_code == 200
    assert before.json() == {"joined": False, "submission_id": None, "submission_status": None}

    join_response = await client.post(f"/hackathons/{hackathon_id}/join", headers=_auth(participant_token))
    assert join_response.status_code == 201

    after = await client.get(f"/hackathons/{hackathon_id}/me", headers=_auth(participant_token))
    assert after.status_code == 200
    assert after.json()["joined"] is True
    assert after.json()["submission_id"] is None
