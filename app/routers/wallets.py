"""Wallets router for wallet management."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import get_current_active_user
from app.models.user import User
from app.schemas.wallet import WalletCreate, WalletResponse, WalletUpdate
from app.services.wallet_service import WalletService

router = APIRouter(prefix="/wallets", tags=["Wallets"])


@router.get("", response_model=list[WalletResponse])
async def get_user_wallets(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[WalletResponse]:
    """
    Get all wallets belonging to the current user.
    """
    wallets = await WalletService.get_user_wallets(db, current_user)
    return [WalletResponse.model_validate(wallet) for wallet in wallets]


@router.post("", response_model=WalletResponse, status_code=status.HTTP_201_CREATED)
async def create_wallet(
    wallet_data: WalletCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> WalletResponse:
    """
    Create a new wallet for the current user.

    - **currency**: 3-letter currency code (default: EUR)
    """
    wallet = await WalletService.create_wallet(db, current_user, wallet_data.currency)
    return WalletResponse.model_validate(wallet)


@router.get("/{wallet_id}", response_model=WalletResponse)
async def get_wallet(
    wallet_id: uuid.UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> WalletResponse:
    """
    Get wallet by ID.

    Regular users can only access their own wallets.
    Staff and superusers can access any wallet.
    """
    wallet = await WalletService.get_wallet_by_id(db, wallet_id, current_user)
    return WalletResponse.model_validate(wallet)


@router.patch("/{wallet_id}", response_model=WalletResponse)
async def update_wallet(
    wallet_id: uuid.UUID,
    wallet_update: WalletUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> WalletResponse:
    """
    Update wallet information.

    - **is_active**: Activate or deactivate the wallet
    """
    wallet = await WalletService.get_wallet_by_id(db, wallet_id, current_user)

    update_data = wallet_update.model_dump(exclude_unset=True)
    if not update_data:
        return WalletResponse.model_validate(wallet)

    updated_wallet = await WalletService.update_wallet(db, wallet, update_data)
    return WalletResponse.model_validate(updated_wallet)
