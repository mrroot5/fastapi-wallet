"""Integration tests for authentication endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient) -> None:
    """Test successful user registration."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "SecurePass123",
            "fullname": "New User",
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["fullname"] == "New User"
    assert data["role"] == "regular"
    assert data["is_active"] is True
    assert "id" in data
    assert "password" not in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient, regular_user: object) -> None:
    """Test registration with duplicate email fails."""
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "regular@example.com",
            "password": "SecurePass123",
            "fullname": "Duplicate User",
        },
    )

    assert response.status_code == 400
    assert "already registered" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient) -> None:
    """Test registration with weak password fails."""
    # Password without number
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": "WeakPassword",
            "fullname": "Test User",
        },
    )
    assert response.status_code == 422

    # Password without uppercase
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": "weakpass123",
            "fullname": "Test User",
        },
    )
    assert response.status_code == 422

    # Password too short
    response = await client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": "Test12",
            "fullname": "Test User",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, regular_user: object) -> None:
    """Test successful login."""
    response = await client.post(
        "/api/auth/login",
        data={
            "username": "regular@example.com",
            "password": "TestPass123",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, regular_user: object) -> None:
    """Test login with wrong password fails."""
    response = await client.post(
        "/api/auth/login",
        data={
            "username": "regular@example.com",
            "password": "WrongPassword",
        },
    )

    assert response.status_code == 401
    assert "incorrect" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_nonexistent_user(client: AsyncClient) -> None:
    """Test login with nonexistent user fails."""
    response = await client.post(
        "/api/auth/login",
        data={
            "username": "nonexistent@example.com",
            "password": "TestPass123",
        },
    )

    assert response.status_code == 401
