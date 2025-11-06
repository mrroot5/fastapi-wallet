"""Integration tests for user endpoints."""

import pytest
from httpx import AsyncClient

from app.models import User


@pytest.mark.asyncio
async def test_get_current_user(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test getting current user information."""
    response = await client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(regular_user.id)
    assert data["email"] == regular_user.email
    assert data["fullname"] == regular_user.fullname
    assert "password" not in data


@pytest.mark.asyncio
async def test_update_current_user_fullname(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test updating current user's fullname."""
    response = await client.patch(
        "/api/users/me",
        json={"fullname": "Updated Name"},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["fullname"] == "Updated Name"


@pytest.mark.asyncio
async def test_update_current_user_password(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test updating current user's password."""
    response = await client.patch(
        "/api/users/me",
        json={"password": "NewSecurePass123"},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 200

    # Verify new password works
    login_response = await client.post(
        "/api/auth/login",
        data={
            "username": regular_user.email,
            "password": "NewSecurePass123",
        },
    )
    assert login_response.status_code == 200


@pytest.mark.asyncio
async def test_update_password_with_weak_password(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test updating password with weak password fails."""
    response = await client.patch(
        "/api/users/me",
        json={"password": "weak"},
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_delete_current_user(
    client: AsyncClient, regular_user: User, regular_user_token: str
) -> None:
    """Test soft deleting current user."""
    response = await client.delete(
        "/api/users/me",
        headers={"Authorization": f"Bearer {regular_user_token}"},
    )

    assert response.status_code == 204

    # Verify user cannot login after deletion
    login_response = await client.post(
        "/api/auth/login",
        data={
            "username": regular_user.email,
            "password": "TestPass123",
        },
    )
    assert login_response.status_code == 401


@pytest.mark.asyncio
async def test_access_protected_route_without_token(client: AsyncClient) -> None:
    """Test accessing protected route without token fails."""
    response = await client.get("/api/users/me")

    assert response.status_code == 401
