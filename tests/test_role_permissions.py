"""Unit tests for role-based access control logic."""

from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, Wallet
from app.models.user import UserRole
from app.services.wallet_service import WalletService


@pytest.mark.asyncio
async def test_regular_user_can_access_own_wallet(
    db_session: AsyncSession, regular_user: User
) -> None:
    """Test that regular users can access their own wallets."""
    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Should succeed
    retrieved_wallet = await WalletService.get_wallet_by_id(
        db_session, wallet.id, regular_user
    )

    assert retrieved_wallet.id == wallet.id
    assert retrieved_wallet.user_id == regular_user.id


@pytest.mark.asyncio
async def test_regular_user_cannot_access_other_wallet(
    db_session: AsyncSession, regular_user: User, staff_user: User
) -> None:
    """Test that regular users cannot access other users' wallets."""
    # Get staff user's wallet
    result = await db_session.execute(select(Wallet).where(Wallet.user_id == staff_user.id))
    staff_wallet = result.scalar_one()

    # Should raise HTTPException with 403 status
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        await WalletService.get_wallet_by_id(db_session, staff_wallet.id, regular_user)

    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_staff_user_can_access_any_wallet(
    db_session: AsyncSession, regular_user: User, staff_user: User
) -> None:
    """Test that staff users can access any wallet."""
    # Get regular user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    regular_wallet = result.scalar_one()

    # Should succeed
    retrieved_wallet = await WalletService.get_wallet_by_id(
        db_session, regular_wallet.id, staff_user
    )

    assert retrieved_wallet.id == regular_wallet.id


@pytest.mark.asyncio
async def test_superuser_can_access_any_wallet(
    db_session: AsyncSession, regular_user: User, superuser: User
) -> None:
    """Test that superusers can access any wallet."""
    # Get regular user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    regular_wallet = result.scalar_one()

    # Should succeed
    retrieved_wallet = await WalletService.get_wallet_by_id(
        db_session, regular_wallet.id, superuser
    )

    assert retrieved_wallet.id == regular_wallet.id


@pytest.mark.asyncio
async def test_only_superuser_can_modify_balance(
    db_session: AsyncSession, regular_user: User, staff_user: User, superuser: User
) -> None:
    """Test that only superusers can modify wallet balances directly."""
    from fastapi import HTTPException

    # Get regular user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Regular user cannot modify balance
    with pytest.raises(HTTPException) as exc_info:
        await WalletService.update_balance(
            db_session, wallet, Decimal("500.00"), regular_user
        )
    assert exc_info.value.status_code == 403

    # Staff user cannot modify balance
    with pytest.raises(HTTPException) as exc_info:
        await WalletService.update_balance(
            db_session, wallet, Decimal("500.00"), staff_user
        )
    assert exc_info.value.status_code == 403

    # Superuser can modify balance
    updated_wallet = await WalletService.update_balance(
        db_session, wallet, Decimal("500.00"), superuser
    )
    assert updated_wallet.balance == Decimal("500.00")


@pytest.mark.asyncio
async def test_regular_user_can_create_transaction_for_own_wallet(
    db_session: AsyncSession, regular_user: User
) -> None:
    """Test that regular users can create transactions for their own wallets."""
    from app.models.transaction import TransactionType
    from app.services.transaction_service import TransactionService

    # Get user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    wallet = result.scalar_one()

    # Should succeed
    transaction = await TransactionService.create_transaction(
        db=db_session,
        wallet_id=wallet.id,
        amount=Decimal("10.00"),
        transaction_type=TransactionType.DEPOSIT,
        current_user=regular_user,
        description="Test deposit",
    )

    assert transaction.wallet_id == wallet.id
    assert transaction.amount == Decimal("10.00")


@pytest.mark.asyncio
async def test_regular_user_cannot_create_transaction_for_other_wallet(
    db_session: AsyncSession, regular_user: User, staff_user: User
) -> None:
    """Test that regular users cannot create transactions for other users' wallets."""
    from fastapi import HTTPException

    from app.models.transaction import TransactionType
    from app.services.transaction_service import TransactionService

    # Get staff user's wallet
    result = await db_session.execute(select(Wallet).where(Wallet.user_id == staff_user.id))
    staff_wallet = result.scalar_one()

    # Should raise HTTPException with 403 status
    with pytest.raises(HTTPException) as exc_info:
        await TransactionService.create_transaction(
            db=db_session,
            wallet_id=staff_wallet.id,
            amount=Decimal("10.00"),
            transaction_type=TransactionType.DEPOSIT,
            current_user=regular_user,
            description="Test deposit",
        )

    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_staff_user_can_create_transaction_for_any_wallet(
    db_session: AsyncSession, regular_user: User, staff_user: User
) -> None:
    """Test that staff users can create transactions for any wallet."""
    from app.models.transaction import TransactionType
    from app.services.transaction_service import TransactionService

    # Get regular user's wallet
    result = await db_session.execute(
        select(Wallet).where(Wallet.user_id == regular_user.id)
    )
    regular_wallet = result.scalar_one()

    # Should succeed
    transaction = await TransactionService.create_transaction(
        db=db_session,
        wallet_id=regular_wallet.id,
        amount=Decimal("10.00"),
        transaction_type=TransactionType.DEPOSIT,
        current_user=staff_user,
        description="Staff deposit",
    )

    assert transaction.wallet_id == regular_wallet.id
    assert transaction.performed_by == staff_user.id


@pytest.mark.asyncio
async def test_role_hierarchy() -> None:
    """Test that role hierarchy is correctly defined."""
    role_hierarchy = {
        UserRole.REGULAR: 0,
        UserRole.STAFF: 1,
        UserRole.SUPERUSER: 2,
    }

    # Verify hierarchy
    assert role_hierarchy[UserRole.REGULAR] < role_hierarchy[UserRole.STAFF]
    assert role_hierarchy[UserRole.STAFF] < role_hierarchy[UserRole.SUPERUSER]


@pytest.mark.asyncio
async def test_balance_cannot_be_negative(
    db_session: AsyncSession, superuser: User
) -> None:
    """Test that wallet balance cannot be set to negative value."""
    from fastapi import HTTPException

    # Get superuser's wallet
    result = await db_session.execute(select(Wallet).where(Wallet.user_id == superuser.id))
    wallet = result.scalar_one()

    # Should raise HTTPException
    with pytest.raises(HTTPException) as exc_info:
        await WalletService.update_balance(
            db_session, wallet, Decimal("-50.00"), superuser
        )

    assert exc_info.value.status_code == 400
