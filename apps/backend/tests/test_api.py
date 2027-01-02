"""Phase 3 REST API tests — auth is overridden; real Postgres via rollback.

Covers the behaviour we care about: channel create/list with membership, the private-channel
authorization guard (403), and DM get-or-create idempotency.
"""

import uuid

from app.models import User


def _user(name: str) -> User:
    return User(clerk_id=f"clerk_{uuid.uuid4()}", username=name)


def _slug(prefix: str = "chan") -> str:
    # Unique per test so it never collides with existing data (slugs are globally unique).
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


async def test_create_and_list_channel(client) -> None:
    http, session, holder = client
    riya = _user("Riya")
    session.add(riya)
    await session.flush()
    holder["user"] = riya

    slug = _slug("deploys")
    created = await http.post(
        "/api/channels", json={"slug": slug, "name": "Deploys", "is_private": False}
    )
    assert created.status_code == 201, created.text
    assert created.json()["slug"] == slug

    listed = await http.get("/api/channels")
    assert listed.status_code == 200
    rows = listed.json()
    match = next(c for c in rows if c["slug"] == slug)
    assert match["is_member"] is True  # creator is auto-joined as owner


async def test_duplicate_slug_conflict(client) -> None:
    http, session, holder = client
    riya = _user("Riya")
    session.add(riya)
    await session.flush()
    holder["user"] = riya

    body = {"slug": _slug("general"), "name": "General", "is_private": False}
    first = await http.post("/api/channels", json=body)
    assert first.status_code == 201
    dup = await http.post("/api/channels", json=body)
    assert dup.status_code == 409


async def test_private_channel_join_forbidden(client) -> None:
    http, session, holder = client
    riya, arjun = _user("Riya"), _user("Arjun")
    session.add_all([riya, arjun])
    await session.flush()

    # Riya creates a private channel…
    holder["user"] = riya
    created = await http.post(
        "/api/channels", json={"slug": _slug("ceo-secret"), "name": "CEO", "is_private": True}
    )
    assert created.status_code == 201
    channel_id = created.json()["id"]

    # …Arjun, not a member, is refused.
    holder["user"] = arjun
    denied = await http.post(f"/api/channels/{channel_id}/join")
    assert denied.status_code == 403


async def test_open_dm_is_idempotent(client) -> None:
    http, session, holder = client
    riya, arjun = _user("Riya"), _user("Arjun")
    session.add_all([riya, arjun])
    await session.flush()
    holder["user"] = riya

    first = await http.post("/api/conversations", json={"other_user_id": str(arjun.id)})
    assert first.status_code == 200, first.text
    second = await http.post("/api/conversations", json={"other_user_id": str(arjun.id)})
    assert second.status_code == 200

    assert first.json()["id"] == second.json()["id"]  # same thread, not a duplicate
    assert set(first.json()["participant_ids"]) == {str(riya.id), str(arjun.id)}


async def test_cannot_dm_yourself(client) -> None:
    http, session, holder = client
    riya = _user("Riya")
    session.add(riya)
    await session.flush()
    holder["user"] = riya

    resp = await http.post("/api/conversations", json={"other_user_id": str(riya.id)})
    assert resp.status_code == 400
