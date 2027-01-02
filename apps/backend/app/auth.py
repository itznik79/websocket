"""Clerk authentication.

We verify Clerk session JWTs locally against Clerk's published public keys (JWKS) — no network
round-trip to Clerk per request, only a cached key fetch. The verified token's ``sub`` claim is the
Clerk user id; on first sight we lazily create a local ``users`` row (fetching the display profile
from Clerk's Backend API once).

Flow (see docs): Authorization: Bearer <jwt> -> verify signature/issuer/expiry -> claims.sub ->
find-or-create User -> hand the User to the route.
"""

import httpx
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.logging import get_logger
from app.models import User

logger = get_logger(__name__)

_CLERK_API_BASE = "https://api.clerk.com/v1"
_bearer = HTTPBearer(auto_error=False)

# Cached JWKS client — fetches Clerk's public keys once and refreshes on key rotation.
_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = PyJWKClient(get_settings().clerk_jwks_url)
    return _jwks_client


def verify_clerk_token(token: str) -> dict:
    """Verify a Clerk session JWT and return its claims, or raise 401."""
    settings = get_settings()
    try:
        signing_key = _get_jwks_client().get_signing_key_from_jwt(token).key
        return jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            issuer=settings.clerk_issuer,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as exc:
        logger.info("Rejected token: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        ) from exc


async def _fetch_clerk_profile(clerk_id: str) -> tuple[str, str | None]:
    """Fetch (username, avatar_url) from Clerk's Backend API for a first-time user."""
    settings = get_settings()
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            f"{_CLERK_API_BASE}/users/{clerk_id}",
            headers={"Authorization": f"Bearer {settings.clerk_secret_key}"},
        )
        resp.raise_for_status()
        data = resp.json()

    emails = data.get("email_addresses") or []
    primary_email = emails[0].get("email_address") if emails else None
    username = (
        data.get("username")
        or data.get("first_name")
        or primary_email
        or f"user-{clerk_id[-6:]}"
    )
    return username, data.get("image_url")


async def get_or_create_user(session: AsyncSession, clerk_id: str) -> User:
    """Return the local User for a Clerk id, creating it (lazy upsert) on first sight."""
    user = (
        await session.execute(select(User).where(User.clerk_id == clerk_id))
    ).scalar_one_or_none()
    if user is not None:
        return user

    username, avatar_url = await _fetch_clerk_profile(clerk_id)
    user = User(clerk_id=clerk_id, username=username, avatar_url=avatar_url)
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        # A concurrent first request created it — fetch the winner.
        await session.rollback()
        user = (
            await session.execute(select(User).where(User.clerk_id == clerk_id))
        ).scalar_one()
    else:
        await session.refresh(user)
    return user


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> User:
    """FastAPI dependency: the authenticated local User, or 401."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token"
        )
    claims = verify_clerk_token(credentials.credentials)
    return await get_or_create_user(session, claims["sub"])
