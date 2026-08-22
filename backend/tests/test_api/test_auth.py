"""Tests for `/auth`: register, login, me, and the no-leaked-password guarantee."""

from __future__ import annotations

from httpx import AsyncClient


async def test_register_login_me(client: AsyncClient) -> None:
    register_response = await client.post(
        "/auth/register",
        json={"email": "alice@example.com", "password": "hunter2222", "full_name": "Alice"},
    )
    assert register_response.status_code == 201
    body = register_response.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["role"] == "participant"
    assert "access_token" in body

    login_response = await client.post(
        "/auth/login", json={"email": "alice@example.com", "password": "hunter2222"}
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    me_response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "alice@example.com"


async def test_login_wrong_password_rejected(client: AsyncClient) -> None:
    await client.post("/auth/register", json={"email": "bob@example.com", "password": "correcthorse"})
    response = await client.post("/auth/login", json={"email": "bob@example.com", "password": "wrongpass"})
    assert response.status_code == 401
    assert response.json()["error_code"] == "invalid_credentials"


async def test_register_duplicate_email_rejected(client: AsyncClient) -> None:
    await client.post("/auth/register", json={"email": "dup@example.com", "password": "hunter2222"})
    response = await client.post("/auth/register", json={"email": "dup@example.com", "password": "hunter2222"})
    assert response.status_code == 409
    assert response.json()["error_code"] == "email_already_exists"


async def test_me_without_token_rejected(client: AsyncClient) -> None:
    response = await client.get("/auth/me")
    assert response.status_code == 401


async def test_response_model_omits_hashed_password(client: AsyncClient) -> None:
    register_response = await client.post(
        "/auth/register", json={"email": "carol@example.com", "password": "hunter2222"}
    )
    login_response = await client.post(
        "/auth/login", json={"email": "carol@example.com", "password": "hunter2222"}
    )
    token = login_response.json()["access_token"]
    me_response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    for body in (register_response.json()["user"], login_response.json()["user"], me_response.json()):
        assert "hashed_password" not in body
