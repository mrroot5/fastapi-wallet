"""Integration tests for transaction endpoints."""

from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Transaction, User, Wallet
from app.models.transaction import TransactionStatus, TransactionType


@pytest.mark.asyncio
async def test_create_immediate_deposit(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test creating an immediate deposit transaction."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()
    initial_balance = wallet.balance

    response = await client.post(
        "/api/transactions",
        json={
            "wallet_id": str(wallet.id),
            "amount": "50.50",
            "transaction_type": "deposit",
            "description": "Test deposit",
        },
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["wallet_id"] == str(wallet.id)
    assert data["amount"] == "50.500000"
    assert data["transaction_type"] == "deposit"
    assert data["status"] == "completed"
    assert data["description"] == "Test deposit"

    # Verify balance updated
    await db_session.refresh(wallet)
    assert wallet.balance == initial_balance + Decimal("50.50")


@pytest.mark.asyncio
async def test_create_withdrawal_with_sufficient_balance(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test creating a withdrawal with sufficient balance."""
    # Get user's wallet (has 100 EUR)
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    response = await client.post(
        "/api/transactions",
        json={
            "wallet_id": str(wallet.id),
            "amount": "30.00",
            "transaction_type": "withdrawal",
            "description": "Test withdrawal",
        },
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "completed"

    # Verify balance updated
    await db_session.refresh(wallet)
    assert wallet.balance == Decimal("70.000000")


@pytest.mark.asyncio
async def test_create_withdrawal_insufficient_balance(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test creating a withdrawal with insufficient balance fails."""
    # Get user's wallet (has 100 EUR)
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    response = await client.post(
        "/api/transactions",
        json={
            "wallet_id": str(wallet.id),
            "amount": "150.00",
            "transaction_type": "withdrawal",
            "description": "Test withdrawal",
        },
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 400
    assert "insufficient" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_scheduled_transaction(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test creating a scheduled transaction."""
    from datetime import datetime, timedelta, timezone

    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    scheduled_time = datetime.now(timezone.utc) + timedelta(days=1)

    response = await client.post(
        "/api/transactions",
        json={
            "wallet_id": str(wallet.id),
            "amount": "25.00",
            "transaction_type": "deposit",
            "description": "Scheduled deposit",
            "scheduled_for": scheduled_time.isoformat(),
        },
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["scheduled_for"] is not None


@pytest.mark.asyncio
async def test_create_recurring_transaction(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test creating a recurring transaction."""
    from datetime import datetime, timedelta, timezone

    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    scheduled_time = datetime.now(timezone.utc) + timedelta(days=1)

    response = await client.post(
        "/api/transactions",
        json={
            "wallet_id": str(wallet.id),
            "amount": "10.00",
            "transaction_type": "deposit",
            "description": "Monthly deposit",
            "scheduled_for": scheduled_time.isoformat(),
            "recurrence_type": "monthly",
        },
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["recurrence_type"] == "monthly"


@pytest.mark.asyncio
async def test_transaction_amount_validation(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test transaction amount validation: min 1."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Test amount below minimum
    response = await client.post(
        "/api/transactions",
        json={
            "wallet_id": str(wallet.id),
            "amount": "0.50",
            "transaction_type": "deposit",
        },
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_transaction_by_id(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test getting a transaction by ID."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Create a transaction
    transaction = Transaction(
        wallet_id=wallet.id,
        amount=Decimal("20.00"),
        transaction_type=TransactionType.DEPOSIT,
        status=TransactionStatus.COMPLETED,
        performed_by=regular_user.id,
    )
    db_session.add(transaction)
    await db_session.commit()
    await db_session.refresh(transaction)

    response = await client.get(
        f"/api/transactions/{transaction.id}",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(transaction.id)
    assert data["amount"] == "20.000000"


@pytest.mark.asyncio
async def test_cancel_pending_transaction(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test cancelling a pending transaction."""
    from datetime import datetime, timedelta, timezone

    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Create a pending transaction
    scheduled_time = datetime.now(timezone.utc) + timedelta(days=1)
    transaction = Transaction(
        wallet_id=wallet.id,
        amount=Decimal("20.00"),
        transaction_type=TransactionType.DEPOSIT,
        status=TransactionStatus.PENDING,
        scheduled_for=scheduled_time,
        performed_by=regular_user.id,
    )
    db_session.add(transaction)
    await db_session.commit()
    await db_session.refresh(transaction)

    response = await client.patch(
        f"/api/transactions/{transaction.id}/cancel",
        json={"reason": "Changed my mind"},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cannot_cancel_completed_transaction(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test that completed transactions cannot be cancelled."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Create a completed transaction
    transaction = Transaction(
        wallet_id=wallet.id,
        amount=Decimal("20.00"),
        transaction_type=TransactionType.DEPOSIT,
        status=TransactionStatus.COMPLETED,
        performed_by=regular_user.id,
    )
    db_session.add(transaction)
    await db_session.commit()
    await db_session.refresh(transaction)

    response = await client.patch(
        f"/api/transactions/{transaction.id}/cancel",
        json={},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_get_wallet_transactions_pagination(
    client: AsyncClient,
    regular_user: User,
    regular_user_token: str,
    db_session: AsyncSession,
) -> None:
    """Test paginated transaction listing."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Create multiple transactions
    for i in range(5):
        transaction = Transaction(
            wallet_id=wallet.id,
            amount=Decimal("10.00"),
            transaction_type=TransactionType.DEPOSIT,
            status=TransactionStatus.COMPLETED,
            performed_by=regular_user.id,
        )
        db_session.add(transaction)

    await db_session.commit()

    # Get first page
    response = await client.get(
        f"/api/transactions?wallet_id={wallet.id}&limit=3",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 3
    assert data["has_more"] is True
    assert data["next_cursor_updated_at"] is not None
    assert data["next_cursor_id"] is not None
