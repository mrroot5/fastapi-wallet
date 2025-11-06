"""Transactions router for transaction management."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import get_current_active_user
from app.models.user import User
from app.schemas.pagination import CursorPagination, PaginatedResponse
from app.schemas.transaction import (
    TransactionCancel,
    TransactionCreate,
    TransactionResponse,
)
from app.services.transaction_service import TransactionService

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    transaction_data: TransactionCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionResponse:
    """
    Create a new transaction (immediate, scheduled, or periodic).

    - **wallet_id**: UUID of the wallet to transact from/to
    - **amount**: Transaction amount (1 EUR, must be positive)
    - **transaction_type**: deposit, withdrawal, transfer_in, or transfer_out
    - **description**: Optional description
    - **scheduled_for**: Optional datetime for scheduled transactions
    - **recurrence_type**: Optional recurrence (daily, weekly, monthly) - requires scheduled_for

    Transaction types:
    - **deposit**: Add money to wallet (immediate)
    - **withdrawal**: Remove money from wallet (checks balance)
    - **transfer_in**: Receive money from another wallet
    - **transfer_out**: Send money to another wallet (checks balance)

    Immediate transactions (no scheduled_for) are executed immediately.
    Scheduled/recurring transactions are marked as PENDING and processed by Celery worker.
    """
    transaction = await TransactionService.create_transaction(
        db=db,
        wallet_id=transaction_data.wallet_id,
        amount=transaction_data.amount,
        transaction_type=transaction_data.transaction_type,
        current_user=current_user,
        description=transaction_data.description,
        scheduled_for=transaction_data.scheduled_for,
        recurrence_type=transaction_data.recurrence_type,
    )
    return TransactionResponse.model_validate(transaction)


@router.get("", response_model=PaginatedResponse[TransactionResponse])
async def get_wallet_transactions(
    wallet_id: uuid.UUID = Query(..., description="Wallet UUID to get transactions for"),
    cursor_updated_at: str | None = Query(None, description="Cursor: updated_at from last item"),
    cursor_id: str | None = Query(None, description="Cursor: id from last item"),
    limit: int = Query(20, ge=1, le=100, description="Number of items per page"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TransactionResponse]:
    """
    Get paginated transactions for a wallet using cursor-based pagination.

    Returns transactions ordered by updated_at DESC (most recent first).

    To get the next page, pass the `next_cursor_updated_at` and `next_cursor_id`
    from the previous response as query parameters.
    """
    from datetime import datetime

    # Parse cursor values
    cursor_updated_at_dt = None
    cursor_id_uuid = None

    if cursor_updated_at:
        try:
            cursor_updated_at_dt = datetime.fromisoformat(cursor_updated_at)
        except ValueError:
            pass

    if cursor_id:
        try:
            cursor_id_uuid = uuid.UUID(cursor_id)
        except ValueError:
            pass

    pagination = CursorPagination(
        cursor_updated_at=cursor_updated_at_dt,
        cursor_id=cursor_id_uuid,
        limit=limit,
    )

    transactions, has_more, next_updated_at, next_id = (
        await TransactionService.get_wallet_transactions(
            db=db,
            wallet_id=wallet_id,
            current_user=current_user,
            pagination=pagination,
        )
    )

    return PaginatedResponse[TransactionResponse](
        items=[TransactionResponse.model_validate(t) for t in transactions],
        next_cursor_updated_at=next_updated_at,
        next_cursor_id=next_id,
        has_more=has_more,
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionResponse:
    """
    Get transaction by ID.

    Regular users can only access transactions from their own wallets.
    Staff and superusers can access any transaction.
    """
    transaction = await TransactionService.get_transaction_by_id(
        db, transaction_id, current_user
    )
    return TransactionResponse.model_validate(transaction)


@router.patch("/{transaction_id}/cancel", response_model=TransactionResponse)
async def cancel_transaction(
    transaction_id: uuid.UUID,
    cancel_data: TransactionCancel,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TransactionResponse:
    """
    Cancel a pending or scheduled transaction.

    Only transactions with status PENDING can be cancelled.
    Regular users can only cancel their own transactions.
    """
    transaction = await TransactionService.get_transaction_by_id(
        db, transaction_id, current_user
    )

    cancelled_transaction = await TransactionService.cancel_transaction(
        db, transaction, current_user
    )

    return TransactionResponse.model_validate(cancelled_transaction)
