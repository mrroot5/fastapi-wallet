"""Wallet Pydantic schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class WalletBase(BaseModel):
    """Base wallet schema."""

    currency: str = Field(default="EUR", min_length=3, max_length=3)


class WalletCreate(WalletBase):
    """Schema for creating a new wallet."""

    pass


class WalletUpdate(BaseModel):
    """Schema for updating wallet information."""

    is_active: bool | None = None


class WalletResponse(WalletBase):
    """Schema for wallet response."""

    id: uuid.UUID
    user_id: uuid.UUID
    balance: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("balance")
    @classmethod
    def validate_balance(cls, v: Decimal) -> Decimal:
        """Validate balance is non-negative."""
        if v < 0:
            raise ValueError("Balance must be non-negative")
        return v

    class Config:
        """Pydantic configuration."""

        from_attributes = True
