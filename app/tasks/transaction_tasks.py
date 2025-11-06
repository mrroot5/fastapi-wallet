"""Celery tasks for processing transactions."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.transaction import (
    RecurrenceType,
    Transaction,
    TransactionStatus,
    TransactionType,
)
from app.models.wallet import Wallet
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.transaction_tasks.process_scheduled_transactions")
def process_scheduled_transactions() -> dict[str, int]:
    """
    Process scheduled and recurring transactions that are due.

    This task runs periodically (every 5 minutes) to:
    1. Find all pending transactions that are scheduled for now or past
    2. Execute them by updating wallet balances
    3. For recurring transactions, create the next scheduled transaction

    Returns:
        dict: Statistics about processed transactions
    """
    import asyncio

    return asyncio.run(_process_scheduled_transactions_async())


async def _process_scheduled_transactions_async() -> dict[str, int]:
    """Async implementation of scheduled transaction processing."""
    now = datetime.now(timezone.utc)
    processed_count = 0
    failed_count = 0

    async with AsyncSessionLocal() as db:
        try:
            # Find all pending transactions that are due
            result = await db.execute(
                select(Transaction).where(
                    Transaction.status == TransactionStatus.PENDING,
                    Transaction.scheduled_for <= now,
                )
            )
            transactions = result.scalars().all()

            for transaction in transactions:
                try:
                    # Get wallet
                    wallet_result = await db.execute(
                        select(Wallet).where(Wallet.id == transaction.wallet_id)
                    )
                    wallet = wallet_result.scalar_one_or_none()

                    if not wallet or wallet.deleted_at is not None:
                        transaction.status = TransactionStatus.FAILED
                        failed_count += 1
                        continue

                    # Process transaction based on type
                    if transaction.transaction_type in [
                        TransactionType.WITHDRAWAL,
                        TransactionType.TRANSFER_OUT,
                    ]:
                        # Check balance
                        if wallet.balance < transaction.amount:
                            transaction.status = TransactionStatus.FAILED
                            failed_count += 1
                            continue

                        wallet.balance -= transaction.amount

                    elif transaction.transaction_type in [
                        TransactionType.DEPOSIT,
                        TransactionType.TRANSFER_IN,
                    ]:
                        wallet.balance += transaction.amount

                    # Mark transaction as completed
                    transaction.status = TransactionStatus.COMPLETED
                    processed_count += 1

                    # Handle recurring transactions
                    if transaction.recurrence_type:
                        next_scheduled = _calculate_next_schedule(
                            transaction.scheduled_for, transaction.recurrence_type
                        )

                        # Create next recurring transaction
                        next_transaction = Transaction(
                            wallet_id=transaction.wallet_id,
                            amount=transaction.amount,
                            transaction_type=transaction.transaction_type,
                            status=TransactionStatus.PENDING,
                            description=transaction.description,
                            scheduled_for=next_scheduled,
                            recurrence_type=transaction.recurrence_type,
                            performed_by=transaction.performed_by,
                        )
                        db.add(next_transaction)

                except Exception as e:
                    # Mark transaction as failed
                    transaction.status = TransactionStatus.FAILED
                    failed_count += 1
                    print(f"Error processing transaction {transaction.id}: {e}")

            await db.commit()

        except Exception as e:
            await db.rollback()
            print(f"Error in scheduled transaction processing: {e}")
            raise

    return {
        "processed": processed_count,
        "failed": failed_count,
        "total": processed_count + failed_count,
    }


def _calculate_next_schedule(current: datetime, recurrence: RecurrenceType) -> datetime:
    """
    Calculate the next scheduled datetime based on recurrence type.

    Args:
        current: Current scheduled datetime
        recurrence: Recurrence type (daily, weekly, monthly)

    Returns:
        datetime: Next scheduled datetime
    """
    if recurrence == RecurrenceType.DAILY:
        return current + timedelta(days=1)
    elif recurrence == RecurrenceType.WEEKLY:
        return current + timedelta(weeks=1)
    elif recurrence == RecurrenceType.MONTHLY:
        # Add one month (approximately)
        # Simple implementation: add 30 days
        # For production, consider using dateutil.relativedelta for accurate month calculations
        return current + timedelta(days=30)

    return current
