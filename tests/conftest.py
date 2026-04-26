"""
pytest configuration — in-memory SQLite DB, overridden settings, async client.

Environment variables are injected before any app module is imported so that
module-level calls to get_settings() (e.g. in db/session.py) pick up the
test values.
"""
import os

# Must be set BEFORE app modules are imported
os.environ.setdefault("FITBIT_CLIENT_ID", "test_client_id")
os.environ.setdefault("FITBIT_CLIENT_SECRET", "test_client_secret")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("WORKER_POLL_INTERVAL_SECONDS", "999")

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

# Clear lru_cache so get_settings() re-reads the env vars above
from app.config import get_settings
get_settings.cache_clear()

from app.main import app
from app.db.session import Base, get_db, engine, AsyncSessionLocal

# ── DB fixture ────────────────────────────────────────────────────────────────

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def db_session():
    # Create all tables fresh for this test function
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        yield session

    # Drop everything so the next test starts clean
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.pop(get_db, None)


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_user(db_session):
    """A pre-created User row for tests that need an authenticated user."""
    from app.models.user import User
    from datetime import datetime, timezone, timedelta
    user = User(
        fitbit_user_id="fitbit_test_123",
        display_name="Test User",
        access_token="test_access_token",
        refresh_token="test_refresh_token",
        token_expires_at=datetime.now(tz=timezone.utc) + timedelta(hours=1),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# ── DB fixture ────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="function")
async def db_session():
    engine = create_async_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSession() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.pop(get_db, None)


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def test_user(db_session):
    """A pre-created User row for tests that need an authenticated user."""
    from app.models.user import User
    from datetime import datetime, timezone, timedelta
    user = User(
        fitbit_user_id="fitbit_test_123",
        display_name="Test User",
        access_token="test_access_token",
        refresh_token="test_refresh_token",
        token_expires_at=datetime.now(tz=timezone.utc) + timedelta(hours=1),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user
