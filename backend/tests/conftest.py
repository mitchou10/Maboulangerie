import base64
import os

# Test encryption keys, built here: nothing written to the repository. Read on first use.
os.environ.setdefault("ENCRYPTION_KEYS", f"test:{base64.b64encode(bytes(32)).decode()}")
os.environ.setdefault("EMAIL_INDEX_KEY", base64.b64encode(bytes(range(32))).decode())

import pytest  # noqa: E402


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def fake_rate_limit_backend():
    """The app's Redis pool is created by its lifespan, which the ASGI test client doesn't run:
    every test gets a fresh in-memory Redis (with Lua, which the rate limiter needs) instead."""
    import fakeredis.aioredis
    from redis_fastapi import RateLimitBackend, get_rate_limit_backend
    from redis_fastapi.ratelimit_backend import _BackendCapabilities

    from app.main import app

    backend = RateLimitBackend(fakeredis.aioredis.FakeRedis(), capabilities=_BackendCapabilities())
    app.dependency_overrides[get_rate_limit_backend] = lambda: backend
    yield
    app.dependency_overrides.pop(get_rate_limit_backend, None)


@pytest.fixture
async def session():
    """A dedicated engine per test, not app.db's module-level singleton, so pooled asyncpg
    connections don't outlive this test's event loop."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.config import DatabaseSettings

    engine = create_async_engine(DatabaseSettings().DATABASE_URL)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db_session:
        yield db_session
    await engine.dispose()


@pytest.fixture
async def client(session):
    import httpx

    from app.core.security.factory import get_current_user
    from app.db import get_db
    from app.main import app

    async def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
    del app.dependency_overrides[get_db]
    app.dependency_overrides.pop(get_current_user, None)
