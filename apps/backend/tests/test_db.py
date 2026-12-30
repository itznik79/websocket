"""Phase 2 database tests — schema round-trip + the two constraints that guard correctness."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Channel, Conversation, Message, User


def _unique_slug() -> str:
    return f"deploys-{uuid.uuid4().hex[:8]}"


async def test_round_trip(session: AsyncSession) -> None:
    """Insert a user + channel + message, then read the message back."""
    user = User(clerk_id=f"clerk_{uuid.uuid4()}", username="Riya")
    channel = Channel(slug=_unique_slug(), name="Deploys")
    session.add_all([user, channel])
    await session.flush()  # assigns generated ids

    msg = Message(
        client_msg_id=uuid.uuid4(),
        author_id=user.id,
        channel_id=channel.id,
        body="Deploy done 🚀",
    )
    session.add(msg)
    await session.flush()

    got = (await session.execute(select(Message).where(Message.id == msg.id))).scalar_one()
    assert got.body == "Deploy done 🚀"
    assert got.channel_id == channel.id
    assert got.conversation_id is None
    assert isinstance(got.id, int)  # BIGINT identity


async def test_single_target_constraint_rejects_dual_target(session: AsyncSession) -> None:
    """A message may target a channel XOR a conversation — never both."""
    user = User(clerk_id=f"clerk_{uuid.uuid4()}", username="Riya")
    channel = Channel(slug=_unique_slug(), name="Deploys")
    conversation = Conversation(pair_key=f"{uuid.uuid4()}:{uuid.uuid4()}")
    session.add_all([user, channel, conversation])
    await session.flush()

    bad = Message(
        client_msg_id=uuid.uuid4(),
        author_id=user.id,
        channel_id=channel.id,
        conversation_id=conversation.id,  # both set -> violates num_nonnulls = 1
        body="orphan",
    )
    session.add(bad)
    with pytest.raises(IntegrityError):
        await session.flush()


async def test_idempotency_unique_author_client_msg(session: AsyncSession) -> None:
    """The same (author, client_msg_id) can only ever insert once."""
    user = User(clerk_id=f"clerk_{uuid.uuid4()}", username="Riya")
    channel = Channel(slug=_unique_slug(), name="Deploys")
    session.add_all([user, channel])
    await session.flush()

    client_msg_id = uuid.uuid4()
    first = Message(
        client_msg_id=client_msg_id, author_id=user.id, channel_id=channel.id, body="first"
    )
    session.add(first)
    await session.flush()

    duplicate = Message(
        client_msg_id=client_msg_id, author_id=user.id, channel_id=channel.id, body="dup"
    )
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        await session.flush()
