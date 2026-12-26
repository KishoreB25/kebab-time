import asyncio
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure backend/ is importable for scripts.* imports during pytest.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.config import get_settings  # noqa: E402
from app.db import make_engine, normalize_database_url  # noqa: E402
from scripts.seed import seed_database  # noqa: E402


@pytest.fixture(scope="session")
def test_db_url() -> str:
    return normalize_database_url(get_settings().test_database_url)


@pytest.fixture(scope="session")
def migrated_test_db(test_db_url: str) -> str:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", test_db_url)
    command.upgrade(cfg, "head")

    async def _seed_once() -> None:
        engine = make_engine(test_db_url, pool_pre_ping=True)
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await seed_database(session)
        finally:
            await engine.dispose()

    asyncio.run(_seed_once())
    return test_db_url


@pytest.fixture
async def db_session(migrated_test_db: str) -> AsyncIterator[AsyncSession]:
    engine = make_engine(migrated_test_db, pool_pre_ping=True)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            yield session
    finally:
        await engine.dispose()
