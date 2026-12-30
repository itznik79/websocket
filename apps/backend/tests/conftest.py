"""Shared test fixtures.

The ``session`` fixture talks to the real Dockerized Postgres (so Postgres-specific CHECK/UNIQUE
constraints are genuinely exercised) and rolls back at the end of each test, leaving no residue.
A fresh engine per test keeps asyncpg connections bound to that test's event loop.
"""

from collections.abc import AsyncGenerator

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings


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
