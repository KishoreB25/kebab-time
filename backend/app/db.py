from collections.abc import AsyncIterator
import sys
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings

if sys.platform == "win32":
    # WHY: psycopg 3 async requires SelectorEventLoop on Windows; default ProactorEventLoop fails.
    import asyncio

    if not isinstance(asyncio.get_event_loop_policy(), asyncio.WindowsSelectorEventLoopPolicy):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def normalize_database_url(url: str) -> str:
    """Ensure SQLAlchemy uses the async-capable psycopg 3 driver for Neon/Render URLs."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def make_engine(url: str | None = None, *, pool_pre_ping: bool = True) -> AsyncEngine:
    db_url = normalize_database_url(url or get_settings().database_url)
    connect_args: dict[str, Any] = {}
    if "-pooler" in db_url:
        # WHY: Neon PgBouncer transaction poolers break named server-side prepared statements.
        connect_args["prepare_threshold"] = None
    return create_async_engine(
        db_url,
        pool_pre_ping=pool_pre_ping,
        pool_size=10,
        max_overflow=20,
        pool_timeout=15,
        connect_args=connect_args,
    )


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        _engine = make_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session
