"""Pagination schemas for cursor-based pagination."""

import uuid
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class CursorPagination(BaseModel):
    """Cursor pagination parameters using updated_at and id."""

    cursor_updated_at: datetime | None = Field(
        None,
        description="Last updated_at value from previous page",
    )
    cursor_id: uuid.UUID | None = Field(
        None,
        description="Last id value from previous page (for tie-breaking)",
    )
    limit: int = Field(default=20, ge=1, le=100, description="Number of items per page")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response with cursor information."""

    items: list[T]
    next_cursor_updated_at: datetime | None = Field(
        None,
        description="updated_at value to use for next page",
    )
    next_cursor_id: uuid.UUID | None = Field(
        None,
        description="id value to use for next page",
    )
    has_more: bool = Field(description="Whether there are more items available")
