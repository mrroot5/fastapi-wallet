"""Transaction Pydantic schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.models.transaction import RecurrenceType, TransactionStatus, TransactionType


class TransactionBase(BaseModel):
    """Base transaction schema."""

    amount: Decimal = Field(..., gt=0, decimal_places=6)
    description: str | None = Field(None, max_length=100)

    @field_validator("amount")
    @classmethod
    def validate_amount_range(cls, v: Decimal) -> Decimal:
        """Validate amount is minimum 1 EUR."""
        if v < Decimal("1.00"):
            raise ValueError("Transaction amount must be at least 1.00 EUR")
        return v


class TransactionCreate(TransactionBase):
    """Schema for creating a new transaction."""

    wallet_id: uuid.UUID
    transaction_type: TransactionType
    scheduled_for: datetime | None = None
    recurrence_type: RecurrenceType | None = None

    @field_validator("recurrence_type")
    @classmethod
    def validate_recurrence(cls, v: RecurrenceType | None, info: dict) -> RecurrenceType | None:
        """Validate that recurring transactions have a scheduled_for date."""
        if v is not None and "scheduled_for" in info.data and info.data["scheduled_for"] is None:
            raise ValueError("Recurring transactions must have a scheduled_for date")
        return v


class TransactionResponse(TransactionBase):
    """Schema for transaction response."""

    id: uuid.UUID
    wallet_id: uuid.UUID
    transaction_type: TransactionType
    status: TransactionStatus
    scheduled_for: datetime | None
    recurrence_type: RecurrenceType | None
    performed_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    class Config:
        """Pydantic configuration."""

        from_attributes = True


class TransactionCancel(BaseModel):
    """Schema for cancelling a transaction."""

    reason: str | None = Field(None, max_length=500)
