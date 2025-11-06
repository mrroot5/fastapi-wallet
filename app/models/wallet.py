"""Wallet database model."""

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


class Wallet(Base, UUIDMixin, TimestampMixin):
    """Wallet model for storing user balances."""

    __tablename__ = "wallets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        default=Decimal("0.000000"),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(3), default="EUR", nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),
                                                        nullable=True,
                                                        default=utc_now())

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="wallets")
    transactions: Mapped[list["Transaction"]] = relationship(
        "Transaction",
        back_populates="wallet",
        cascade="all, delete-orphan",
    )

    # Constraints
    __table_args__ = (CheckConstraint("balance >= 0", name="balance_non_negative"),)

    def __repr__(self) -> str:
        """String representation of Wallet."""
        return f"<Wallet(id={self.id}, user_id={self.user_id}, balance={self.balance} {self.currency})>"
