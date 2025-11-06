"""Wallet service for business logic related to wallets."""

import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole
from app.models.wallet import Wallet


class WalletService:
    """Service class for wallet operations."""

    @staticmethod
    async def create_wallet(db: AsyncSession, user: User, currency: str = "EUR") -> Wallet:
        """
        Create a new wallet for a user.

        Args:
            db: Database session
            user: User who owns the wallet
            currency: Wallet currency (default: EUR)

        Returns:
            Wallet: Created wallet
        """
        new_wallet = Wallet(
            user_id=user.id,
            balance=Decimal("0.000000"),
            currency=currency.upper(),
        )
        db.add(new_wallet)
        await db.commit()
        await db.refresh(new_wallet)

        return new_wallet

    @staticmethod
    async def get_wallet_by_id(
        db: AsyncSession, wallet_id: uuid.UUID, current_user: User
    ) -> Wallet:
        """
        Get wallet by ID with permission check.

        Args:
            db: Database session
            wallet_id: Wallet UUID
            current_user: Current authenticated user

        Returns:
            Wallet: Wallet if found and user has permission

        Raises:
            HTTPException: If wallet not found or user lacks permission
        """
        result = await db.execute(
            select(Wallet).where(
                Wallet.id == wallet_id,
                Wallet.deleted_at.is_(None),
            )
        )
        wallet = result.scalar_one_or_none()

        if not wallet:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Wallet not found",
            )

        # Permission check: regular users can only access their own wallets
        if current_user.role == UserRole.REGULAR and wallet.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access this wallet",
            )

        return wallet

    @staticmethod
    async def get_user_wallets(db: AsyncSession, user: User) -> list[Wallet]:
        """
        Get all active wallets for a user.

        Args:
            db: Database session
            user: User who owns the wallets

        Returns:
            list[Wallet]: List of user's wallets
        """
        result = await db.execute(
            select(Wallet).where(
                Wallet.user_id == user.id,
                Wallet.deleted_at.is_(None),
            )
        )
        return list(result.scalars().all())

    @staticmethod
    async def update_wallet(
        db: AsyncSession, wallet: Wallet, update_data: dict
    ) -> Wallet:
        """
        Update wallet information.

        Args:
            db: Database session
            wallet: Wallet to update
            update_data: Dictionary with fields to update

        Returns:
            Wallet: Updated wallet
        """
        for field, value in update_data.items():
            if value is not None:
                setattr(wallet, field, value)

        await db.commit()
        await db.refresh(wallet)

        return wallet

    @staticmethod
    async def update_balance(
        db: AsyncSession,
        wallet: Wallet,
        amount: Decimal,
        current_user: User,
    ) -> Wallet:
        """
        Update wallet balance (superuser only).

        Args:
            db: Database session
            wallet: Wallet to update
            amount: New balance amount
            current_user: Current user (must be superuser)

        Returns:
            Wallet: Updated wallet

        Raises:
            HTTPException: If user is not superuser or balance is negative
        """
        if current_user.role != UserRole.SUPERUSER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only superusers can modify wallet balances",
            )

        if amount < Decimal("0"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Balance cannot be negative",
            )

        wallet.balance = amount
        await db.commit()
        await db.refresh(wallet)

        return wallet
