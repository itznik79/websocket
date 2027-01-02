"""Direct-message (1:1 conversation) endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.authz import assert_conversation_participant, get_or_create_conversation
from app.db import get_session
from app.models import Conversation, ConversationParticipant, Message, User
from app.schemas import ConversationCreate, ConversationOut
from app.serializers import serialize_message

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


async def _participant_ids(session: AsyncSession, conversation_id) -> list:
    return list(
        (
            await session.execute(
                select(ConversationParticipant.user_id).where(
                    ConversationParticipant.conversation_id == conversation_id
                )
            )
        )
        .scalars()
        .all()
    )


@router.post("", response_model=ConversationOut)
async def open_conversation(
    body: ConversationCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ConversationOut:
    """Open (or get the existing) 1:1 DM between the caller and another user."""
    if body.other_user_id == user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot open a DM with yourself"
        )
    other = (
        await session.execute(select(User).where(User.id == body.other_user_id))
    ).scalar_one_or_none()
    if other is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    conversation = await get_or_create_conversation(session, user.id, other.id)
    return ConversationOut(
        id=conversation.id,
        participant_ids=await _participant_ids(session, conversation.id),
        created_at=conversation.created_at,
    )


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[ConversationOut]:
    """List the caller's DM threads."""
    conversation_ids = (
        (
            await session.execute(
                select(ConversationParticipant.conversation_id).where(
                    ConversationParticipant.user_id == user.id
                )
            )
        )
        .scalars()
        .all()
    )
    out: list[ConversationOut] = []
    for cid in conversation_ids:
        conv = (
            await session.execute(select(Conversation).where(Conversation.id == cid))
        ).scalar_one()
        out.append(
            ConversationOut(
                id=conv.id,
                participant_ids=await _participant_ids(session, cid),
                created_at=conv.created_at,
            )
        )
    return out


@router.get("/{conversation_id}/messages")
async def conversation_messages(
    conversation_id: uuid.UUID,
    before: int | None = Query(default=None, description="Return messages with id < before"),
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    """DM history (participants only), keyset-paginated on the BIGINT message id."""
    await assert_conversation_participant(session, user.id, conversation_id)

    stmt = (
        select(Message, User)
        .join(User, Message.author_id == User.id)
        .where(Message.conversation_id == conversation_id, Message.deleted_at.is_(None))
    )
    if before is not None:
        stmt = stmt.where(Message.id < before)
    stmt = stmt.order_by(Message.id.desc()).limit(limit)

    rows = (await session.execute(stmt)).all()
    return [serialize_message(m, u.id, u.username, u.avatar_url) for m, u in reversed(rows)]
