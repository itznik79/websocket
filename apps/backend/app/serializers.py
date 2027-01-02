"""JSON-safe serialization shared by the Socket.IO events and the REST history endpoints.

Keeping one serializer guarantees a live `message:new` event and a message loaded from history have
the identical shape, so the client renders them the same way. Keys are camelCase to match the
frontend event protocol; values are JSON primitives (socket.io can't serialize UUID/datetime).
"""

import uuid

from app.models import Message


def serialize_message(
    msg: Message, author_id: uuid.UUID, username: str, avatar_url: str | None
) -> dict:
    return {
        "id": msg.id,
        "clientMsgId": str(msg.client_msg_id),
        "channelId": str(msg.channel_id) if msg.channel_id else None,
        "conversationId": str(msg.conversation_id) if msg.conversation_id else None,
        "body": msg.body,
        "createdAt": msg.created_at.isoformat(),
        "editedAt": msg.edited_at.isoformat() if msg.edited_at else None,
        "author": {
            "id": str(author_id),
            "username": username,
            "avatarUrl": avatar_url,
        },
    }
