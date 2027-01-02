"""Phase 4 Socket.IO tests — live server + real AsyncClient, Clerk verify mocked, real DB.

Covers: connect refused without a token, the authenticated ping round-trip, and the channel:join
authorization guard (member → ok, non-member → forbidden). Seed rows are cleaned up afterwards.
"""

import asyncio
import uuid

import pytest
import pytest_asyncio
import socketio
import uvicorn
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import socket as socket_module
from app.config import get_settings
from app.main import socket_app
from app.models import Channel, ChannelMember, User

PORT = 8123
BASE = f"http://127.0.0.1:{PORT}"


@pytest_asyncio.fixture
async def seeded(monkeypatch):
    """Seed a user, a channel they belong to, and a channel they don't; mock Clerk verify."""
    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    clerk_id = f"clerk_sock_{uuid.uuid4()}"

    async with sessionmaker() as s:
        user = User(clerk_id=clerk_id, username="Riya")
        member_ch = Channel(slug=f"sock-{uuid.uuid4().hex[:8]}", name="Member", is_private=False)
        other_ch = Channel(slug=f"sock-{uuid.uuid4().hex[:8]}", name="Other", is_private=False)
        s.add_all([user, member_ch, other_ch])
        await s.flush()
        s.add(ChannelMember(channel_id=member_ch.id, user_id=user.id, role="owner"))
        await s.commit()
        ids = {
            "user": user.id,
            "member_ch": member_ch.id,
            "other_ch": other_ch.id,
        }

    # Any token is accepted and maps to our seeded user.
    monkeypatch.setattr(socket_module, "verify_clerk_token", lambda token: {"sub": clerk_id})

    yield ids

    async with sessionmaker() as s:
        await s.execute(delete(ChannelMember).where(ChannelMember.user_id == ids["user"]))
        await s.execute(
            delete(Channel).where(Channel.id.in_([ids["member_ch"], ids["other_ch"]]))
        )
        await s.execute(delete(User).where(User.id == ids["user"]))
        await s.commit()
    await engine.dispose()


@pytest_asyncio.fixture
async def server():
    """Run the combined Socket.IO + FastAPI ASGI app on a local port for the duration of a test."""
    config = uvicorn.Config(socket_app, host="127.0.0.1", port=PORT, log_level="warning")
    srv = uvicorn.Server(config)
    srv.install_signal_handlers = lambda: None  # we're not the main process owner here
    task = asyncio.create_task(srv.serve())
    while not srv.started:  # noqa: ASYNC110 — uvicorn exposes no Event for readiness
        await asyncio.sleep(0.05)
    yield
    srv.should_exit = True
    await task


async def test_connect_requires_token(server, seeded) -> None:
    client = socketio.AsyncClient()
    with pytest.raises(socketio.exceptions.ConnectionError):
        await client.connect(BASE, transports=["websocket"])  # no auth -> refused
    if client.connected:
        await client.disconnect()


async def test_ping_and_channel_authorization(server, seeded) -> None:
    client = socketio.AsyncClient()
    await client.connect(BASE, auth={"token": "valid"}, transports=["websocket"])
    try:
        pong = await client.call("ping:test", {})
        assert pong["pong"] is True
        assert pong["you"] == "Riya"

        joined = await client.call("channel:join", {"channelId": str(seeded["member_ch"])})
        assert joined["ok"] is True

        denied = await client.call("channel:join", {"channelId": str(seeded["other_ch"])})
        assert denied["ok"] is False
        assert denied["error"] == "forbidden"
    finally:
        await client.disconnect()
