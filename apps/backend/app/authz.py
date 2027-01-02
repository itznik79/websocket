"""Authorization guards and access helpers.

One authorization brain, many callers: used by the REST routers now and by the Socket.IO message
handlers in later phases. Authentication answers "who are you"; these answer "are you allowed to
touch this". Never trust a client-supplied channel/conversation id without one of these checks.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    ChannelMember,
    Conversation,
    ConversationParticipant,
)


async def is_channel_member(
    session: AsyncSession, user_id: uuid.UUID, channel_id: uuid.UUID
) -> bool:
    row = await session.execute(
        select(ChannelMember.user_id).where(
            ChannelMember.channel_id == channel_id,
            ChannelMember.user_id == user_id,
        )
    )
    return row.first() is not None


async def assert_channel_member(
    session: AsyncSession, user_id: uuid.UUID, channel_id: uuid.UUID
) -> None:
    if not await is_channel_member(session, user_id, channel_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a channel member")


async def is_conversation_participant(
    session: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> bool:
    row = await session.execute(
        select(ConversationParticipant.user_id).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == user_id,
        )
    )
    return row.first() is not None


async def assert_conversation_participant(
    session: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    if not await is_conversation_participant(session, user_id, conversation_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not a conversation participant"
        )


def pair_key(a: uuid.UUID, b: uuid.UUID) -> str:
    """Order-independent fingerprint of two users — the basis of DM uniqueness."""
    return ":".join(sorted([str(a), str(b)]))


async def get_or_create_conversation(
    session: AsyncSession, user_a: uuid.UUID, user_b: uuid.UUID
) -> Conversation:
    """Return the 1:1 DM between two users, creating it (and both participant rows) if absent.

    UNIQUE(pair_key) guarantees there is never more than one thread per pair, even if two
    'open DM' requests race — the loser catches the IntegrityError and reads the winner.
    """
    key = pair_key(user_a, user_b)
    existing = (
        await session.execute(select(Conversation).where(Conversation.pair_key == key))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    conversation = Conversation(pair_key=key)
    session.add(conversation)
    try:
        await session.flush()  # assigns conversation.id
        session.add_all(
            [
                ConversationParticipant(conversation_id=conversation.id, user_id=user_a),
                ConversationParticipant(conversation_id=conversation.id, user_id=user_b),
            ]
        )
        await session.commit()
    except Exception:
        await session.rollback()
        conversation = (
            await session.execute(select(Conversation).where(Conversation.pair_key == key))
        ).scalar_one()
    else:
        await session.refresh(conversation)
    return conversation
