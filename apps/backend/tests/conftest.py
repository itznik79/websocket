"""Shared test fixtures.

`session` — a standalone session (used by the DB model tests).
`client` — an httpx client bound to the FastAPI app with auth + DB overridden so router tests hit
real Postgres but commit into a savepoint that is rolled back at the end of each test.

Everything talks to the real Dockerized Postgres (so Postgres-specific CHECK/UNIQUE constraints are
genuinely exercised) and rolls back, leaving no residue. A fresh engine per test keeps asyncpg
connections bound to that test's event loop.
"""

from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth import get_current_user
from app.config import get_settings
from app.db import get_session
from app.main import create_app


@pytest_asyncio.fixture
async def session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as s:
        try:
            yield s
        finally:
            await s.rollback()
    await engine.dispose()


@pytest_asyncio.fixture
async def client():
    """Yield (http_client, session, holder).

    The app's DB session is bound to an outer transaction; handler commits land in savepoints that
    the outer rollback discards. `holder["user"]` sets who `get_current_user` returns (so tests can
    switch identities, e.g. Riya vs Arjun) without minting real Clerk tokens.
    """
    engine = create_async_engine(get_settings().database_url)
    conn = await engine.connect()
    outer = await conn.begin()
    sessionmaker = async_sessionmaker(
        bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )

    async with sessionmaker() as test_session:
        holder: dict = {}

        async def _override_session() -> AsyncGenerator[AsyncSession, None]:
            yield test_session

        async def _override_user():
            return holder["user"]

        app = create_app()
        app.dependency_overrides[get_session] = _override_session
        app.dependency_overrides[get_current_user] = _override_user

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as http:
            yield http, test_session, holder

    await outer.rollback()
    await conn.close()
    await engine.dispose()
