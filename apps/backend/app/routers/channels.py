"""Channel CRUD + membership."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.authz import assert_channel_member, is_channel_member
from app.db import get_session
from app.models import Channel, ChannelMember, Message, User
from app.schemas import ChannelCreate, ChannelListItem, ChannelOut
from app.serializers import serialize_message

router = APIRouter(prefix="/api/channels", tags=["channels"])


@router.post("", response_model=ChannelOut, status_code=status.HTTP_201_CREATED)
async def create_channel(
    body: ChannelCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Channel:
    """Create a channel; the creator becomes its owner-member."""
    channel = Channel(slug=body.slug, name=body.name, is_private=body.is_private)
    session.add(channel)
    try:
        await session.flush()  # surfaces a duplicate-slug conflict before we add membership
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Slug already taken"
        ) from exc

    session.add(ChannelMember(channel_id=channel.id, user_id=user.id, role="owner"))
    await session.commit()
    await session.refresh(channel)
    return channel


@router.get("", response_model=list[ChannelListItem])
async def list_channels(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[ChannelListItem]:
    """List channels the user can see: all public ones + any private ones they belong to."""
    member_ids = set(
        (
            await session.execute(
                select(ChannelMember.channel_id).where(ChannelMember.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    channels = (
        (
            await session.execute(
                select(Channel)
                .where(or_(Channel.is_private.is_(False), Channel.id.in_(member_ids)))
                .order_by(Channel.created_at)
            )
        )
        .scalars()
        .all()
    )
    return [
        ChannelListItem(
            id=c.id,
            slug=c.slug,
            name=c.name,
            is_private=c.is_private,
            created_at=c.created_at,
            is_member=c.id in member_ids,
        )
        for c in channels
    ]


@router.post("/{channel_id}/join")
async def join_channel(
    channel_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    """Join a channel. Public: anyone may join. Private: must already be a member (invite-only)."""
    channel = (
        await session.execute(select(Channel).where(Channel.id == channel_id))
    ).scalar_one_or_none()
    if channel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")

    already_member = await is_channel_member(session, user.id, channel.id)
    if channel.is_private and not already_member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Channel is private")

    if not already_member:
        session.add(ChannelMember(channel_id=channel.id, user_id=user.id, role="member"))
        await session.commit()
    return {"joined": True}


@router.get("/{channel_id}/messages")
async def channel_messages(
    channel_id: uuid.UUID,
    before: int | None = Query(default=None, description="Return messages with id < before"),
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    """Channel history (members only), keyset-paginated on the BIGINT message id."""
    await assert_channel_member(session, user.id, channel_id)

    stmt = (
        select(Message, User)
        .join(User, Message.author_id == User.id)
        .where(Message.channel_id == channel_id, Message.deleted_at.is_(None))
    )
    if before is not None:
        stmt = stmt.where(Message.id < before)
    stmt = stmt.order_by(Message.id.desc()).limit(limit)

    rows = (await session.execute(stmt)).all()
    # Fetched newest-first for the cursor; return ascending for natural rendering.
    return [serialize_message(m, u.id, u.username, u.avatar_url) for m, u in reversed(rows)]
