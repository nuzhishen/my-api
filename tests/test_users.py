import pytest
from httpx import AsyncClient


async def test_get_me(client: AsyncClient, user_headers, test_user):
    resp = await client.get("/api/v1/users/me", headers=user_headers)
    assert resp.status_code == 200
    assert resp.json()["email"] == "user@example.com"


async def test_get_me_no_auth(client: AsyncClient):
    resp = await client.get("/api/v1/users/me")
    assert resp.status_code == 403


async def test_get_me_inactive(client: AsyncClient, user_headers, db_session):
    from sqlalchemy import select
    from app.models.user import User

    result = await db_session.execute(select(User).where(User.email == "user@example.com"))
    user = result.scalar_one()
    user.is_active = False
    await db_session.commit()

    resp = await client.get("/api/v1/users/me", headers=user_headers)
    assert resp.status_code == 400


async def test_list_users_as_admin(client: AsyncClient, admin_headers, test_user):
    resp = await client.get("/api/v1/users/", headers=admin_headers)
    assert resp.status_code == 200
    emails = [u["email"] for u in resp.json()]
    assert "user@example.com" in emails


async def test_list_users_as_regular_user(client: AsyncClient, user_headers):
    resp = await client.get("/api/v1/users/", headers=user_headers)
    assert resp.status_code == 403


async def test_list_users_pagination(client: AsyncClient, admin_headers, test_user):
    resp = await client.get("/api/v1/users/?skip=0&limit=1", headers=admin_headers)
    assert resp.status_code == 200
    assert len(resp.json()) <= 1


async def test_get_user_self(client: AsyncClient, user_headers, test_user):
    resp = await client.get(f"/api/v1/users/{test_user['id']}", headers=user_headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == test_user["id"]


async def test_get_user_other_as_regular(client: AsyncClient, user_headers, test_superuser):
    resp = await client.get(f"/api/v1/users/{test_superuser.id}", headers=user_headers)
    assert resp.status_code == 403


async def test_get_user_other_as_admin(client: AsyncClient, admin_headers, test_user):
    resp = await client.get(f"/api/v1/users/{test_user['id']}", headers=admin_headers)
    assert resp.status_code == 200


async def test_get_user_not_found(client: AsyncClient, admin_headers):
    resp = await client.get("/api/v1/users/99999", headers=admin_headers)
    assert resp.status_code == 404


async def test_update_user_self(client: AsyncClient, user_headers, test_user):
    resp = await client.patch(
        f"/api/v1/users/{test_user['id']}",
        json={"username": "renamed"},
        headers=user_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "renamed"


async def test_update_user_password(client: AsyncClient, user_headers, test_user, client_factory=None):
    resp = await client.patch(
        f"/api/v1/users/{test_user['id']}",
        json={"password": "newpassword999"},
        headers=user_headers,
    )
    assert resp.status_code == 200

    login = await client.post(
        "/api/v1/auth/login",
        data={"username": "user@example.com", "password": "newpassword999"},
    )
    assert login.status_code == 200


async def test_update_user_as_admin(client: AsyncClient, admin_headers, test_user):
    resp = await client.patch(
        f"/api/v1/users/{test_user['id']}",
        json={"username": "admin_renamed"},
        headers=admin_headers,
    )
    assert resp.status_code == 200


async def test_update_user_other_as_regular(client: AsyncClient, user_headers, test_superuser):
    resp = await client.patch(
        f"/api/v1/users/{test_superuser.id}",
        json={"username": "hack"},
        headers=user_headers,
    )
    assert resp.status_code == 403


async def test_update_user_not_found(client: AsyncClient, admin_headers):
    resp = await client.patch(
        "/api/v1/users/99999",
        json={"username": "nobody"},
        headers=admin_headers,
    )
    assert resp.status_code == 404


async def test_delete_user_as_admin(client: AsyncClient, admin_headers, test_user):
    resp = await client.delete(f"/api/v1/users/{test_user['id']}", headers=admin_headers)
    assert resp.status_code == 204

    # Confirm gone
    resp2 = await client.get(f"/api/v1/users/{test_user['id']}", headers=admin_headers)
    assert resp2.status_code == 404


async def test_delete_user_not_found(client: AsyncClient, admin_headers):
    resp = await client.delete("/api/v1/users/99999", headers=admin_headers)
    assert resp.status_code == 404


async def test_delete_user_as_regular(client: AsyncClient, user_headers, test_user):
    resp = await client.delete(f"/api/v1/users/{test_user['id']}", headers=user_headers)
    assert resp.status_code == 403
