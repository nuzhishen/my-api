import pytest
from httpx import AsyncClient


async def test_create_role(client: AsyncClient, admin_headers):
    resp = await client.post(
        "/api/v1/roles/",
        json={"name": "editor", "description": "Can edit content"},
        headers=admin_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "editor"
    assert data["description"] == "Can edit content"


async def test_create_role_no_description(client: AsyncClient, admin_headers):
    resp = await client.post(
        "/api/v1/roles/", json={"name": "viewer"}, headers=admin_headers
    )
    assert resp.status_code == 201
    assert resp.json()["description"] is None


async def test_create_role_duplicate(client: AsyncClient, admin_headers):
    await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    resp = await client.post(
        "/api/v1/roles/", json={"name": "editor"}, headers=admin_headers
    )
    assert resp.status_code == 400


async def test_create_role_not_admin(client: AsyncClient, user_headers):
    resp = await client.post(
        "/api/v1/roles/", json={"name": "editor"}, headers=user_headers
    )
    assert resp.status_code == 403


async def test_list_roles(client: AsyncClient, admin_headers):
    await client.post("/api/v1/roles/", json={"name": "r1"}, headers=admin_headers)
    await client.post("/api/v1/roles/", json={"name": "r2"}, headers=admin_headers)
    resp = await client.get("/api/v1/roles/", headers=admin_headers)
    assert resp.status_code == 200
    names = [r["name"] for r in resp.json()]
    assert "r1" in names and "r2" in names


async def test_list_roles_not_admin(client: AsyncClient, user_headers):
    resp = await client.get("/api/v1/roles/", headers=user_headers)
    assert resp.status_code == 403


async def test_assign_role(client: AsyncClient, admin_headers, test_user):
    role = (
        await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    ).json()
    resp = await client.post(
        f"/api/v1/roles/users/{test_user['id']}/roles/{role['id']}",
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert any(r["name"] == "editor" for r in resp.json()["roles"])


async def test_assign_role_idempotent(client: AsyncClient, admin_headers, test_user):
    """Assigning the same role twice should not duplicate it."""
    role = (
        await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    ).json()
    uid, rid = test_user["id"], role["id"]
    await client.post(f"/api/v1/roles/users/{uid}/roles/{rid}", headers=admin_headers)
    resp = await client.post(f"/api/v1/roles/users/{uid}/roles/{rid}", headers=admin_headers)
    assert resp.status_code == 200
    role_names = [r["name"] for r in resp.json()["roles"]]
    assert role_names.count("editor") == 1


async def test_assign_role_user_not_found(client: AsyncClient, admin_headers):
    role = (
        await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    ).json()
    resp = await client.post(
        f"/api/v1/roles/users/99999/roles/{role['id']}", headers=admin_headers
    )
    assert resp.status_code == 404


async def test_assign_role_not_found(client: AsyncClient, admin_headers, test_user):
    resp = await client.post(
        f"/api/v1/roles/users/{test_user['id']}/roles/99999", headers=admin_headers
    )
    assert resp.status_code == 404


async def test_remove_role(client: AsyncClient, admin_headers, test_user):
    role = (
        await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    ).json()
    uid, rid = test_user["id"], role["id"]
    await client.post(f"/api/v1/roles/users/{uid}/roles/{rid}", headers=admin_headers)

    resp = await client.delete(f"/api/v1/roles/users/{uid}/roles/{rid}", headers=admin_headers)
    assert resp.status_code == 200
    assert not any(r["name"] == "editor" for r in resp.json()["roles"])


async def test_remove_role_not_assigned(client: AsyncClient, admin_headers, test_user):
    """Removing a role that isn't assigned should be safe (no-op)."""
    role = (
        await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    ).json()
    resp = await client.delete(
        f"/api/v1/roles/users/{test_user['id']}/roles/{role['id']}", headers=admin_headers
    )
    assert resp.status_code == 200


async def test_remove_role_user_not_found(client: AsyncClient, admin_headers):
    role = (
        await client.post("/api/v1/roles/", json={"name": "editor"}, headers=admin_headers)
    ).json()
    resp = await client.delete(
        f"/api/v1/roles/users/99999/roles/{role['id']}", headers=admin_headers
    )
    assert resp.status_code == 404


async def test_remove_role_not_found(client: AsyncClient, admin_headers, test_user):
    resp = await client.delete(
        f"/api/v1/roles/users/{test_user['id']}/roles/99999", headers=admin_headers
    )
    assert resp.status_code == 404
