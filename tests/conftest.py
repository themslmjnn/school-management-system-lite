import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import NullPool, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncSession,
    create_async_engine,
)

from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.database.base import Base
from school_management_system_lite.core.database.connection import (
    build_session_factory,
)
from school_management_system_lite.core.dependencies.database import get_db_session
from school_management_system_lite.core.limiter import limiter
from school_management_system_lite.core.redis.client import build_redis_client
from school_management_system_lite.main import app
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_user

TEST_REDIS_DB = 1
TEST_DB_NAME_SUFFIX = "_test"
REDIS_PING_TIMEOUT_SECONDS = 2

settings = get_settings()

SYNC_DB_URL = make_url(settings.DATABASE_URL).set(drivername="postgresql+psycopg2")

test_engine = create_async_engine(url=settings.DATABASE_URL, poolclass=NullPool)

_app_session_factory = build_session_factory(test_engine)


def _find_unsafe_reasons() -> list[str]:
    reasons: list[str] = []

    if settings.ENVIRONMENT != "test":
        reasons.append(f"ENVIRONMENT is '{settings.ENVIRONMENT}', expected 'test'")

    database_name = make_url(settings.DATABASE_URL).database

    if not database_name or not database_name.lower().endswith(TEST_DB_NAME_SUFFIX):
        reasons.append(
            f"database name '{database_name}' does not end with '{TEST_DB_NAME_SUFFIX}'"
        )

    redis_db = int(urlsplit(settings.REDIS_URL).path.lstrip("/") or 0)

    if redis_db != TEST_REDIS_DB:
        reasons.append(f"Redis DB is {redis_db}, expected {TEST_REDIS_DB}")

    return reasons


def _build_session(connection: AsyncConnection) -> AsyncSession:
    return _app_session_factory(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )


@asynccontextmanager
async def _build_client(
    connection: AsyncConnection,
    *,
    raise_app_exceptions: bool,
) -> AsyncIterator[AsyncClient]:
    async def override_get_db_session() -> AsyncIterator[AsyncSession]:
        async with _build_session(connection) as request_session:
            yield request_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    try:
        async with AsyncClient(
            transport=ASGITransport(
                app=app,
                raise_app_exceptions=raise_app_exceptions,
            ),
            base_url="http://test",
        ) as client:
            yield client

    finally:
        app.dependency_overrides.pop(get_db_session, None)


@pytest.fixture(scope="session", autouse=True)
def _guard_test_environment() -> None:
    reasons = _find_unsafe_reasons()

    if reasons:
        pytest.exit(
            "Refusing to run tests: " + "; ".join(reasons),
            returncode=2,
        )


@pytest.fixture(scope="session", autouse=True)
def _disable_rate_limiting() -> None:
    limiter.enabled = False


@pytest.fixture(scope="session")
def create_tables(_guard_test_environment: None) -> Iterator[None]:
    sync_engine = create_engine(SYNC_DB_URL, poolclass=NullPool)

    try:
        Base.metadata.drop_all(sync_engine)
        Base.metadata.create_all(sync_engine)

        yield

    finally:
        Base.metadata.drop_all(sync_engine)

        sync_engine.dispose()


@pytest_asyncio.fixture
async def test_db_connection(
    create_tables: None,
) -> AsyncIterator[AsyncConnection]:
    async with test_engine.connect() as connection:
        outer_transaction = await connection.begin()

        try:
            yield connection

        finally:
            await outer_transaction.rollback()


@pytest_asyncio.fixture
async def test_db_session(
    test_db_connection: AsyncConnection,
) -> AsyncIterator[AsyncSession]:
    async with _build_session(test_db_connection) as session:
        yield session


@pytest_asyncio.fixture
async def integration_client(
    test_db_session: AsyncSession,
    test_db_connection: AsyncConnection,
) -> AsyncIterator[AsyncClient]:
    async with _build_client(test_db_connection, raise_app_exceptions=True) as client:
        yield client


@pytest_asyncio.fixture
async def server_error_client(
    test_db_session: AsyncSession,
    test_db_connection: AsyncConnection,
) -> AsyncIterator[AsyncClient]:
    async with _build_client(test_db_connection, raise_app_exceptions=False) as client:
        yield client


@pytest_asyncio.fixture
async def test_redis_client(
    _guard_test_environment: None,
) -> AsyncIterator[Redis]:
    redis_client = build_redis_client(settings)

    try:
        try:
            await asyncio.wait_for(
                redis_client.ping(),
                timeout=REDIS_PING_TIMEOUT_SECONDS,
            )

        except RedisError, OSError, TimeoutError:
            pytest.skip("Redis is unavailable")

        await redis_client.flushdb()

        app.state.redis_client = redis_client

        try:
            yield redis_client

        finally:
            app.state.redis_client = None

    finally:
        await redis_client.aclose()


@pytest.fixture
def no_redis() -> Iterator[None]:
    app.state.redis_client = None

    try:
        yield

    finally:
        app.state.redis_client = None


@pytest.fixture
def limiter_on(_guard_test_environment: None) -> Iterator[None]:
    limiter.enabled = True
    limiter.reset()

    try:
        yield

    finally:
        limiter.reset()
        limiter.enabled = False


@pytest_asyncio.fixture
async def system_admin(test_db_session: AsyncSession) -> User:
    return await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)


@pytest_asyncio.fixture
async def director(test_db_session: AsyncSession) -> User:
    return await make_user(test_db_session, role=UserRole.DIRECTOR)


@pytest_asyncio.fixture
async def teacher(test_db_session: AsyncSession) -> User:
    return await make_user(test_db_session, role=UserRole.TEACHER)


@pytest_asyncio.fixture
async def student(test_db_session: AsyncSession) -> User:
    return await make_user(test_db_session, role=UserRole.STUDENT)
