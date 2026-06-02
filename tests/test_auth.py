import pytest
from httpx import AsyncClient


async def test_register_success(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "username": "newuser", "password": "pass1234"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "new@example.com"
    assert "password" not in data
    assert data["roles"] == []


async def test_register_duplicate_email(client: AsyncClient, test_user):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "username": "other", "password": "pass1234"},
    )
    assert resp.status_code == 400
    assert "Email" in resp.json()["detail"]


async def test_register_duplicate_username(client: AsyncClient, test_user):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "username": "testuser", "password": "pass1234"},
    )
    assert resp.status_code == 400
    assert "Username" in resp.json()["detail"]


async def test_login_success(client: AsyncClient, test_user):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "user@example.com", "password": "password123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


async def test_login_wrong_password(client: AsyncClient, test_user):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "user@example.com", "password": "wrong"},
    )
    assert resp.status_code == 401


async def test_login_unknown_email(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "nobody@example.com", "password": "pass"},
    )
    assert resp.status_code == 401


async def test_login_inactive_user(client: AsyncClient, test_user, db_session):
    from sqlalchemy import select
    from app.models.user import User

    result = await db_session.execute(select(User).where(User.email == "user@example.com"))
    user = result.scalar_one()
    user.is_active = False
    await db_session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "user@example.com", "password": "password123"},
    )
    assert resp.status_code == 400


async def test_refresh_success(client: AsyncClient, user_tokens):
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": user_tokens["refresh_token"]},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    # new tokens must differ from old ones
    assert data["refresh_token"] != user_tokens["refresh_token"]


async def test_refresh_invalid_token(client: AsyncClient):
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": "notavalidtoken"})
    assert resp.status_code == 401


async def test_refresh_revoked_token(client: AsyncClient, user_tokens):
    # Use once – token gets revoked and replaced
    await client.post("/api/v1/auth/refresh", json={"refresh_token": user_tokens["refresh_token"]})
    # Second use must fail
    resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": user_tokens["refresh_token"]}
    )
    assert resp.status_code == 401


async def test_refresh_with_access_token(client: AsyncClient, user_tokens):
    """Access token cannot be used as refresh token."""
    resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": user_tokens["access_token"]}
    )
    assert resp.status_code == 401


async def test_refresh_inactive_user(client: AsyncClient, user_tokens, db_session):
    from sqlalchemy import select
    from app.models.user import User

    result = await db_session.execute(select(User).where(User.email == "user@example.com"))
    user = result.scalar_one()
    user.is_active = False
    await db_session.commit()

    resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": user_tokens["refresh_token"]}
    )
    assert resp.status_code == 401


async def test_logout_success(client: AsyncClient, user_tokens):
    resp = await client.post(
        "/api/v1/auth/logout", json={"refresh_token": user_tokens["refresh_token"]}
    )
    assert resp.status_code == 204

    # Token is now unusable
    resp2 = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": user_tokens["refresh_token"]}
    )
    assert resp2.status_code == 401


async def test_logout_nonexistent_token(client: AsyncClient):
    """Logout is idempotent – unknown token returns 204."""
    resp = await client.post("/api/v1/auth/logout", json={"refresh_token": "doesnotexist"})
    assert resp.status_code == 204


async def test_logout_all(client: AsyncClient, user_headers, user_tokens):
    resp = await client.post("/api/v1/auth/logout-all", headers=user_headers)
    assert resp.status_code == 204

    # Original refresh token must now be invalid
    resp2 = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": user_tokens["refresh_token"]}
    )
    assert resp2.status_code == 401


async def test_access_with_refresh_token(client: AsyncClient, user_tokens):
    """Refresh token cannot be used as access token."""
    headers = {"Authorization": f"Bearer {user_tokens['refresh_token']}"}
    resp = await client.get("/api/v1/users/me", headers=headers)
    assert resp.status_code == 401


async def test_access_with_invalid_token(client: AsyncClient):
    resp = await client.get(
        "/api/v1/users/me", headers={"Authorization": "Bearer totallyinvalid"}
    )
    assert resp.status_code == 401


async def test_access_deleted_user(client: AsyncClient, test_user, user_tokens, admin_tokens):
    # Delete user via admin
    await client.delete(
        f"/api/v1/users/{test_user['id']}",
        headers={"Authorization": f"Bearer {admin_tokens['access_token']}"},
    )
    # Old access token for deleted user must fail
    resp = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {user_tokens['access_token']}"},
    )
    assert resp.status_code == 401
