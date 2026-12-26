import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session, get_session_factory
from app.models import ApiToken

TokenKind = Literal["session", "mcp", "eval"]

TOKEN_TTL: dict[TokenKind, timedelta] = {
    "session": timedelta(days=7),
    "mcp": timedelta(days=30),
    "eval": timedelta(days=1),
}

_hasher = PasswordHasher()
_bearer = HTTPBearer(auto_error=False)


def hash_password(plain: str) -> str:
    # WHY: Argon2id protects low-entropy user passwords against offline brute-force attacks.
    return _hasher.hash(plain)


def verify_password(plain: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return _hasher.verify(password_hash, plain)
    except (VerifyMismatchError, InvalidHashError):
        return False


def hash_token(raw_token: str) -> str:
    # WHY: High-entropy random tokens only need fast SHA-256 so a DB leak never exposes usable tokens.
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


async def issue_token(
    session: AsyncSession,
    user_id: UUID,
    kind: TokenKind,
    *,
    ttl: timedelta | None = None,
) -> tuple[str, str, datetime]:
    """Generate a random bearer token, persist only its SHA-256 digest and 8-char prefix."""
    raw_token = secrets.token_urlsafe(32)
    token_prefix = raw_token[:8]
    expires_at = datetime.now(UTC) + (ttl if ttl is not None else TOKEN_TTL[kind])
    session.add(
        ApiToken(
            token_hash=hash_token(raw_token),
            token_prefix=token_prefix,
            user_id=user_id,
            kind=kind,
            expires_at=expires_at,
        )
    )
    await session.flush()
    return raw_token, token_prefix, expires_at


async def resolve_token(session: AsyncSession, raw_token: str) -> UUID | None:
    """Resolve a bearer token to its owning user_id if active, unexpired, and unrevoked."""
    if not raw_token:
        return None
    digest = hash_token(raw_token)
    now = datetime.now(UTC)
    stmt = select(ApiToken.user_id).where(
        ApiToken.token_hash == digest,
        ApiToken.revoked_at.is_(None),
        ApiToken.expires_at > now,
    )
    return await session.scalar(stmt)


async def resolve_token_standalone(raw_token: str) -> UUID | None:
    """Session-opening helper for MCP TokenVerifier (outside FastAPI DI)."""
    factory = get_session_factory()
    async with factory() as session:
        return await resolve_token(session, raw_token)


async def revoke_mcp_token(session: AsyncSession, user_id: UUID, prefix: str) -> bool:
    """Revoke an active MCP token belonging strictly to user_id."""
    now = datetime.now(UTC)
    stmt = (
        update(ApiToken)
        .where(
            ApiToken.user_id == user_id,
            ApiToken.kind == "mcp",
            ApiToken.token_prefix == prefix,
            ApiToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
        .returning(ApiToken.token_prefix)
    )
    row = (await session.execute(stmt)).first()
    return row is not None


async def require_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> UUID:
    """FastAPI dependency extracting authenticated user_id strictly from the bearer token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    user_id = await resolve_token(session, credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, expired, or revoked token",
        )
    return user_id


class SlidingWindowRateLimiter:
    """Simple in-memory per-IP sliding-window limiter for unauthenticated /api/eval/token."""

    def __init__(self, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True

    def reset(self) -> None:
        self._hits.clear()


eval_rate_limiter = SlidingWindowRateLimiter(window_seconds=60)
