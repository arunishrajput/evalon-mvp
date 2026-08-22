"""Shared test fixtures: an isolated DB transaction per test, and an HTTP client wired to it.

There's no separate test database in this stack (`02-ARCHITECTURE.md` never
introduces one) — tests run against the same Postgres the dev/seed data lives
in. Each test gets its own connection with an outer transaction that's rolled
back afterward, so nothing written here is ever actually committed, no matter
how many tests run or in what order.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.core.rate_limit import limiter
from app.database import get_session
from app.main import app

# A dedicated engine, not the app's module-level `engine` from `app.database`. pytest-asyncio
# gives every test its own event loop, but asyncpg connections are bound to the loop that
# created them; a *pooled* connection handed to a later test's loop breaks with "attached to
# a different loop". NullPool sidesteps this entirely — every checkout is a fresh connection,
# every checkin actually closes it, so nothing ever crosses a loop boundary.
_test_engine = create_async_engine(get_settings().database_url, poolclass=NullPool)

# The 10/min `/auth/*` limiter is a single process-wide instance, shared by every
# test in this run. Disabled here so a large test suite can't trip it and turn
# into a flaky 429 — rate limiting itself isn't part of Phase 4's test list.
limiter.enabled = False


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """A session bound to a single connection + outer transaction, rolled back after the test."""
    async with _test_engine.connect() as connection:
        await connection.begin()
        session_factory = async_sessionmaker(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        async with session_factory() as session:
            yield session
        await connection.rollback()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """An HTTP client that runs every request against `db_session`'s rolled-back transaction."""

    async def _override_get_session() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_session] = _override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test/api/v1") as ac:
        yield ac
    app.dependency_overrides.clear()
