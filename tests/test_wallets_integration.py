"""Integration tests for wallet endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, Wallet


@pytest.mark.asyncio
async def test_get_user_wallets(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test getting user's wallets."""
    response = await client.get(
        "/api/wallets",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["user_id"] == str(regular_user.id)
    assert "balance" in data[0]


@pytest.mark.asyncio
async def test_create_wallet(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test creating a new wallet."""
    response = await client.post(
        "/api/wallets",
        json={"currency": "USD"},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["currency"] == "USD"
    assert data["balance"] == "0.000000"
    assert data["user_id"] == str(regular_user.id)
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_get_wallet_by_id(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test getting wallet by ID."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    response = await client.get(
        f"/api/wallets/{wallet.id}",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(wallet.id)
    assert data["user_id"] == str(regular_user.id)


@pytest.mark.asyncio
async def test_regular_user_cannot_access_other_wallet(
    client: AsyncClient,
    regular_user: User,
    staff_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test that regular users cannot access other users' wallets."""
    # Get staff user's wallet
    result = await db_session.execute(select(Wallet).where(Wallet.user_id == staff_user.id))
    staff_wallet = result.scalar_one()

    response = await client.get(
        f"/api/wallets/{staff_wallet.id}",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_staff_user_can_access_any_wallet(
    client: AsyncClient,
    regular_user: User,
    staff_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test that staff users can access any wallet."""
    # Get regular user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    regular_wallet = result.scalar_one()

    response = await client.get(
        f"/api/wallets/{regular_wallet.id}",
        headers={"Authorization": f"Bearer {staff_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(regular_wallet.id)


@pytest.mark.asyncio
async def test_update_wallet(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test updating wallet."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    response = await client.patch(
        f"/api/wallets/{wallet.id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["is_active"] is False


@pytest.mark.asyncio
async def test_get_wallet_without_auth(client: AsyncClient, regular_user: User) -> None:
    """Test that accessing wallet without authentication fails."""
    response = await client.get("/api/wallets")

    assert response.status_code == 401
