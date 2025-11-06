"""Transaction database model."""

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class TransactionType(str, enum.Enum):
    """Transaction type enumeration."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"


class TransactionStatus(str, enum.Enum):
    """Transaction status enumeration."""

    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RecurrenceType(str, enum.Enum):
    """Recurrence type for periodic transactions."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class Transaction(Base, UUIDMixin, TimestampMixin):
    """Transaction model for tracking wallet operations."""

    __tablename__ = "transactions"

    wallet_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("wallets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )
    transaction_type: Mapped[TransactionType] = mapped_column(
        Enum(TransactionType, name="transaction_type"),
        nullable=False,
    )
    status: Mapped[TransactionStatus] = mapped_column(
        Enum(TransactionStatus, name="transaction_status"),
        default=TransactionStatus.PENDING,
        nullable=False,
        index=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Scheduling fields
    scheduled_for: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    recurrence_type: Mapped[RecurrenceType | None] = mapped_column(
        Enum(RecurrenceType, name="recurrence_type"),
        nullable=True,
    )

    # Track who performed the transaction
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    wallet: Mapped["Wallet"] = relationship("Wallet", back_populates="transactions")
    performed_by_user: Mapped["User"] = relationship(
        "User",
        back_populates="performed_transactions",
        foreign_keys=[performed_by],
    )

    # Constraints
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        # Composite index for efficient querying
        Index("ix_transactions_wallet_updated", "wallet_id", "updated_at"),
        Index("ix_transactions_status_updated", "status", "updated_at"),
    )

    def __repr__(self) -> str:
        """String representation of Transaction."""
        return (
            f"<Transaction(id={self.id}, wallet_id={self.wallet_id}, "
            f"amount={self.amount}, type={self.transaction_type}, status={self.status})>"
        )
