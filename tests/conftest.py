"""Pytest configuration and fixtures."""

import asyncio
from collections.abc import AsyncGenerator, Generator
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Base, User, Wallet
from app.models.user import UserRole

# Test database URL (use a separate test database)
TEST_DATABASE_URL = settings.DATABASE_URL.replace("/wallet_db", "/wallet_test_db")

# Create test engine
test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh database session for each test."""
    # Create all tables
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create session
    async with TestSessionLocal() as session:
        yield session

    # Drop all tables after test
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create a test client with database dependency override."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def regular_user(db_session: AsyncSession) -> User:
    """Create a regular test user with a wallet."""
    user = User(
        email="regular@example.com",
        password_hash=get_password_hash("TestPass123"),
        fullname="Regular User",
        role=UserRole.REGULAR,
    )
    db_session.add(user)
    await db_session.flush()

    wallet = Wallet(
        user_id=user.id,
        balance=Decimal("100.000000"),
        currency="EUR",
    )
    db_session.add(wallet)

    await db_session.commit()
    await db_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def staff_user(db_session: AsyncSession) -> User:
    """Create a staff test user with a wallet."""
    user = User(
        email="staff@example.com",
        password_hash=get_password_hash("TestPass123"),
        fullname="Staff User",
        role=UserRole.STAFF,
    )
    db_session.add(user)
    await db_session.flush()

    wallet = Wallet(
        user_id=user.id,
        balance=Decimal("200.000000"),
        currency="EUR",
    )
    db_session.add(wallet)

    await db_session.commit()
    await db_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def superuser(db_session: AsyncSession) -> User:
    """Create a superuser test user with a wallet."""
    user = User(
        email="superuser@example.com",
        password_hash=get_password_hash("TestPass123"),
        fullname="Super User",
        role=UserRole.SUPERUSER,
    )
    db_session.add(user)
    await db_session.flush()

    wallet = Wallet(
        user_id=user.id,
        balance=Decimal("500.000000"),
        currency="EUR",
    )
    db_session.add(wallet)

    await db_session.commit()
    await db_session.refresh(user)

    return user


@pytest.fixture
def regular_user_token(regular_user: User) -> str:
    """Generate JWT token for regular user."""
    return create_access_token(data={"sub": str(regular_user.id)})


@pytest.fixture
def staff_user_token(staff_user: User) -> str:
    """Generate JWT token for staff user."""
    return create_access_token(data={"sub": str(staff_user.id)})


@pytest.fixture
def superuser_token(superuser: User) -> str:
    """Generate JWT token for superuser."""
    return create_access_token(data={"sub": str(superuser.id)})
