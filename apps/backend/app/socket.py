"""Socket.IO realtime gateway.

Phase 4 scope: an authenticated socket pipe + room management only. Identity is established ONCE at
the handshake (reusing the Phase 3 Clerk verify + user upsert); after that the socket is trusted.
Joining a channel/DM room re-checks authorization server-side. Message send/persist/broadcast is
Phase 5; presence tracking is Phase 7.

Handlers open their own DB session (no FastAPI dependency injection inside Socket.IO handlers).
"""

import uuid
from contextlib import asynccontextmanager

import socketio
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import get_or_create_user, verify_clerk_token
from app.authz import is_channel_member, is_conversation_participant
from app.config import get_settings
from app.db import get_sessionmaker
from app.logging import get_logger
from app.models import Message
from app.schemas import MessageSend
from app.serializers import serialize_message

logger = get_logger(__name__)


@asynccontextmanager
async def socket_session():
    """A short-lived DB session for a socket handler."""
    async with get_sessionmaker()() as session:
        yield session


def create_socket_server() -> socketio.AsyncServer:
    """Build the Socket.IO server and register its event handlers."""
    settings = get_settings()
    sio = socketio.AsyncServer(
        async_mode="asgi",
        cors_allowed_origins=settings.cors_origins,
    )

    @sio.event
    async def connect(sid: str, environ: dict, auth: dict | None) -> None:
        """Authenticated handshake. Reject the connection if the Clerk token is missing/invalid."""
        token = (auth or {}).get("token")
        if not token:
            raise ConnectionRefusedError("Missing auth token")
        try:
            claims = verify_clerk_token(token)
        except HTTPException as exc:
            raise ConnectionRefusedError("Invalid auth token") from exc

        async with socket_session() as db:
            user = await get_or_create_user(db, claims["sub"])

        await sio.save_session(
            sid,
            {"user_id": str(user.id), "username": user.username, "avatar_url": user.avatar_url},
        )
        await sio.enter_room(sid, f"user:{user.id}")  # personal room for targeted events
        logger.info("socket connected sid=%s user=%s", sid, user.username)

    @sio.event
    async def disconnect(sid: str) -> None:
        session = await sio.get_session(sid)
        logger.info("socket disconnected sid=%s user=%s", sid, session.get("username"))
        # Phase 7 decrements the presence ref-count here.

    @sio.on("channel:join")
    async def channel_join(sid: str, data: dict | None) -> dict:
        session = await sio.get_session(sid)
        channel_id = (data or {}).get("channelId")
        if not channel_id:
            return {"ok": False, "error": "channelId required"}
        async with socket_session() as db:
            allowed = await is_channel_member(
                db, uuid.UUID(session["user_id"]), uuid.UUID(channel_id)
            )
        if not allowed:
            return {"ok": False, "error": "forbidden"}
        await sio.enter_room(sid, f"channel:{channel_id}")
        return {"ok": True, "room": f"channel:{channel_id}"}

    @sio.on("channel:leave")
    async def channel_leave(sid: str, data: dict | None) -> dict:
        channel_id = (data or {}).get("channelId")
        if channel_id:
            await sio.leave_room(sid, f"channel:{channel_id}")
        return {"ok": True}

    @sio.on("dm:open")
    async def dm_open(sid: str, data: dict | None) -> dict:
        session = await sio.get_session(sid)
        conversation_id = (data or {}).get("conversationId")
        if not conversation_id:
            return {"ok": False, "error": "conversationId required"}
        async with socket_session() as db:
            allowed = await is_conversation_participant(
                db, uuid.UUID(session["user_id"]), uuid.UUID(conversation_id)
            )
        if not allowed:
            return {"ok": False, "error": "forbidden"}
        await sio.enter_room(sid, f"dm:{conversation_id}")
        return {"ok": True, "room": f"dm:{conversation_id}"}

    @sio.on("message:send")
    async def message_send(sid: str, data: dict | None) -> dict:
        """Validate → authorize → persist (before ack) → broadcast → ack with the canonical id."""
        session = await sio.get_session(sid)
        author_id = uuid.UUID(session["user_id"])
        try:
            payload = MessageSend.model_validate(data or {})
        except ValidationError:
            return {"ok": False, "error": "invalid"}

        async with socket_session() as db:
            if payload.channel_id is not None:
                allowed = await is_channel_member(db, author_id, payload.channel_id)
            else:
                allowed = await is_conversation_participant(db, author_id, payload.conversation_id)
            if not allowed:
                return {"ok": False, "error": "forbidden"}

            message = Message(
                client_msg_id=payload.client_msg_id,
                author_id=author_id,
                channel_id=payload.channel_id,
                conversation_id=payload.conversation_id,
                body=payload.body,
            )
            db.add(message)
            try:
                await db.commit()
                await db.refresh(message)
            except IntegrityError:
                # Duplicate (author_id, client_msg_id) — a retry. Return the already-stored message.
                await db.rollback()
                message = (
                    await db.execute(
                        select(Message).where(
                            Message.author_id == author_id,
                            Message.client_msg_id == payload.client_msg_id,
                        )
                    )
                ).scalar_one()

        out = serialize_message(
            message, author_id, session["username"], session.get("avatar_url")
        )
        room = (
            f"channel:{payload.channel_id}"
            if payload.channel_id is not None
            else f"dm:{payload.conversation_id}"
        )
        # Deliver to the room, but not back to the sender's own socket — the ack reconciles its
        # optimistic bubble; the sender's OTHER devices still receive message:new.
        await sio.emit("message:new", out, room=room, skip_sid=sid)
        return {
            "ok": True,
            "clientMsgId": str(payload.client_msg_id),
            "id": message.id,
            "createdAt": message.created_at.isoformat(),
        }

    @sio.on("ping:test")
    async def ping_test(sid: str, data: dict | None) -> dict:
        """Temporary round-trip proof that the authenticated pipe works both ways."""
        session = await sio.get_session(sid)
        return {"pong": True, "you": session.get("username")}

    return sio
