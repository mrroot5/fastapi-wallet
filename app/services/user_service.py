"""User service for business logic related to users."""

import uuid
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.user import User
from app.models.wallet import Wallet
from app.schemas.user import UserCreate


class UserService:
    """Service class for user operations."""

    @staticmethod
    async def create_user(db: AsyncSession, user_data: UserCreate) -> User:
        """
        Create a new user and automatically create a default wallet.

        Args:
            db: Database session
            user_data: User creation data

        Returns:
            User: Created user with wallet

        Raises:
            HTTPException: If email already exists
        """
        # Check if email already exists
        result = await db.execute(select(User).where(User.email == user_data.email))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

        # Hash password
        hashed_password = get_password_hash(user_data.password)

        # Create user
        new_user = User(
            email=user_data.email,
            password_hash=hashed_password,
            fullname=user_data.fullname,
        )
        db.add(new_user)
        await db.flush()  # Flush to get user.id

        # Create default wallet for the user
        default_wallet = Wallet(
            user_id=new_user.id,
            balance=Decimal("0.000000"),
            currency="EUR",
        )
        db.add(default_wallet)

        await db.commit()
        await db.refresh(new_user)

        return new_user

    @staticmethod
    async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
        """
        Authenticate a user by email and password.

        Args:
            db: Database session
            email: User email
            password: Plain text password

        Returns:
            User | None: User if authenticated, None otherwise
        """
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user:
            return None

        if not verify_password(password, user.password_hash):
            return None

        if not user.is_active or user.deleted_at is not None:
            return None

        return user

    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
        """
        Get user by ID.

        Args:
            db: Database session
            user_id: User UUID

        Returns:
            User | None: User if found, None otherwise
        """
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def update_user(db: AsyncSession, user: User, update_data: dict) -> User:
        """
        Update user information.

        Args:
            db: Database session
            user: User to update
            update_data: Dictionary with fields to update

        Returns:
            User: Updated user
        """
        if "password" in update_data and update_data["password"] is not None:
            update_data["password_hash"] = get_password_hash(update_data.pop("password"))

        for field, value in update_data.items():
            if value is not None:
                setattr(user, field, value)

        await db.commit()
        await db.refresh(user)

        return user

    @staticmethod
    async def soft_delete_user(db: AsyncSession, user: User) -> None:
        """
        Soft delete a user by setting deleted_at timestamp.

        Args:
            db: Database session
            user: User to soft delete
        """
        from datetime import datetime, timezone

        user.deleted_at = datetime.now(timezone.utc)
        user.is_active = False

        await db.commit()
