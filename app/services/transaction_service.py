"""Transaction service for business logic related to transactions."""

import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import (Transaction, TransactionStatus,
                                    TransactionType)
from app.models.user import User, UserRole
from app.models.wallet import Wallet
from app.schemas.pagination import CursorPagination


class TransactionService:
    """Service class for transaction operations."""

    @staticmethod
    async def create_transaction(
        db: AsyncSession,
        wallet_id: uuid.UUID,
        amount: Decimal,
        transaction_type: TransactionType,
        current_user: User,
        description: str | None = None,
        scheduled_for: datetime | None = None,
        recurrence_type: str | None = None,
    ) -> Transaction:
        """
        Create a new transaction.

        Args:
            db: Database session
            wallet_id: Wallet UUID
            amount: Transaction amount
            transaction_type: Type of transaction
            current_user: User creating the transaction
            description: Optional description
            scheduled_for: Optional scheduled datetime
            recurrence_type: Optional recurrence type for periodic transactions

        Returns:
            Transaction: Created transaction

        Raises:
            HTTPException: If validation fails or insufficient balance
        """
        # Get wallet
        result = await db.execute(select(Wallet).where(Wallet.id == wallet_id))
        wallet = result.scalar_one_or_none()

        if not wallet:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Wallet not found",
            )

        # Permission check: regular users can only transact from their own wallets
        if current_user.role == UserRole.REGULAR and wallet.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to create transactions for this wallet",
            )

        # Determine transaction status
        if scheduled_for is not None:
            transaction_status = TransactionStatus.PENDING
        else:
            transaction_status = TransactionStatus.COMPLETED

        # For immediate transactions, check balance for withdrawals/transfers out
        if transaction_status == TransactionStatus.COMPLETED:
            if transaction_type in [TransactionType.WITHDRAWAL, TransactionType.TRANSFER_OUT]:
                if wallet.balance < amount:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Insufficient balance",
                    )

                # Deduct from wallet
                wallet.balance -= amount

            elif transaction_type in [TransactionType.DEPOSIT, TransactionType.TRANSFER_IN]:
                # Add to wallet
                wallet.balance += amount

        # Create transaction
        new_transaction = Transaction(
            wallet_id=wallet_id,
            amount=amount,
            transaction_type=transaction_type,
            status=transaction_status,
            description=description,
            scheduled_for=scheduled_for,
            recurrence_type=recurrence_type,
            performed_by=current_user.id,
        )
        db.add(new_transaction)

        await db.commit()
        await db.refresh(new_transaction)

        return new_transaction

    @staticmethod
    async def get_transaction_by_id(
        db: AsyncSession,
        transaction_id: uuid.UUID,
        current_user: User,
    ) -> Transaction:
        """
        Get transaction by ID with permission check.

        Args:
            db: Database session
            transaction_id: Transaction UUID
            current_user: Current authenticated user

        Returns:
            Transaction: Transaction if found and user has permission

        Raises:
            HTTPException: If transaction not found or user lacks permission
        """
        result = await db.execute(
            select(Transaction).where(Transaction.id == transaction_id)
        )
        transaction = result.scalar_one_or_none()

        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found",
            )

        # Get wallet to check ownership
        result = await db.execute(select(Wallet).where(Wallet.id == transaction.wallet_id))
        wallet = result.scalar_one_or_none()

        if not wallet:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Wallet not found",
            )

        # Permission check
        if current_user.role == UserRole.REGULAR and wallet.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access this transaction",
            )

        return transaction

    @staticmethod
    async def get_wallet_transactions(
        db: AsyncSession,
        wallet_id: uuid.UUID,
        current_user: User,
        pagination: CursorPagination,
    ) -> tuple[list[Transaction], bool, datetime | None, uuid.UUID | None]:
        """
        Get paginated transactions for a wallet using cursor-based pagination.

        Args:
            db: Database session
            wallet_id: Wallet UUID
            current_user: Current authenticated user
            pagination: Pagination parameters

        Returns:
            tuple: (transactions, has_more, next_cursor_updated_at, next_cursor_id)

        Raises:
            HTTPException: If wallet not found or user lacks permission
        """
        # Get wallet and check permissions
        result = await db.execute(select(Wallet).where(Wallet.id == wallet_id))
        wallet = result.scalar_one_or_none()

        if not wallet:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Wallet not found",
            )

        # Permission check
        if current_user.role == UserRole.REGULAR and wallet.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access these transactions",
            )

        # Build query with cursor
        query = select(Transaction).where(Transaction.wallet_id == wallet_id)

        # Apply cursor filtering
        if pagination.cursor_updated_at is not None and pagination.cursor_id is not None:
            query = query.where(
                or_(
                    Transaction.updated_at < pagination.cursor_updated_at,
                    and_(
                        Transaction.updated_at == pagination.cursor_updated_at,
                        Transaction.id < pagination.cursor_id,
                    ),
                )
            )

        # Order by updated_at DESC, then id DESC for consistent pagination
        query = query.order_by(Transaction.updated_at.desc(), Transaction.id.desc())

        # Fetch limit + 1 to check if there are more items
        query = query.limit(pagination.limit + 1)

        result = await db.execute(query)
        transactions = list(result.scalars().all())

        # Check if there are more items
        has_more = len(transactions) > pagination.limit
        if has_more:
            transactions = transactions[: pagination.limit]

        # Get next cursor values
        next_cursor_updated_at = None
        next_cursor_id = None

        if has_more and transactions:
            last_transaction = transactions[-1]
            next_cursor_updated_at = last_transaction.updated_at
            next_cursor_id = last_transaction.id

        return transactions, has_more, next_cursor_updated_at, next_cursor_id

    @staticmethod
    async def cancel_transaction(
        db: AsyncSession,
        transaction: Transaction,
        current_user: User,
    ) -> Transaction:
        """
        Cancel a pending or scheduled transaction.

        Args:
            db: Database session
            transaction: Transaction to cancel
            current_user: Current authenticated user

        Returns:
            Transaction: Cancelled transaction

        Raises:
            HTTPException: If transaction cannot be cancelled
        """
        # Only pending transactions can be cancelled
        if transaction.status != TransactionStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot cancel transaction with status: {transaction.status.value}",
            )

        # Permission check: only wallet owner or staff can cancel
        result = await db.execute(select(Wallet).where(Wallet.id == transaction.wallet_id))
        wallet = result.scalar_one_or_none()

        if current_user.role == UserRole.REGULAR and wallet.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to cancel this transaction",
            )

        transaction.status = TransactionStatus.CANCELLED
        await db.commit()
        await db.refresh(transaction)

        return transaction
