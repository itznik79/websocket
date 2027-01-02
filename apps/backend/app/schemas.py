"""Pydantic v2 request/response models for the REST API.

These are the validated boundary between the outside world and our ORM — clients never send raw
SQL-shaped data, and we never leak internal-only fields (e.g. clerk_id) in responses.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Slugs: lowercase letters/numbers/hyphens, 2–32 chars (e.g. "deploys", "team-pixel").
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    avatar_url: str | None = None


class ChannelCreate(BaseModel):
    slug: str = Field(min_length=2, max_length=32, pattern=SLUG_PATTERN)
    name: str = Field(min_length=1, max_length=80)
    is_private: bool = False


class ChannelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    is_private: bool
    created_at: datetime


class ChannelListItem(ChannelOut):
    is_member: bool = False


class ConversationCreate(BaseModel):
    other_user_id: uuid.UUID


class ConversationOut(BaseModel):
    id: uuid.UUID
    participant_ids: list[uuid.UUID]
    created_at: datetime


class MessageSend(BaseModel):
    """Inbound `message:send` socket payload. Client keys are camelCase."""

    model_config = ConfigDict(populate_by_name=True)

    client_msg_id: uuid.UUID = Field(alias="clientMsgId")
    channel_id: uuid.UUID | None = Field(default=None, alias="channelId")
    conversation_id: uuid.UUID | None = Field(default=None, alias="conversationId")
    body: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def exactly_one_target(self) -> "MessageSend":
        if (self.channel_id is None) == (self.conversation_id is None):
            raise ValueError("exactly one of channelId / conversationId is required")
        return self
