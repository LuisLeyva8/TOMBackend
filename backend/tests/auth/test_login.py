import pytest


async def test_login_ok(client):
    resp = await client.post("/api/login", json={"usuario": "admin", "password": "password"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["categoria_id"] == 1
    assert data["token"].count(".") == 2
    assert data["user"]["usuario"] == "admin"


async def test_login_bad_password(client):
    resp = await client.post("/api/login", json={"usuario": "admin", "password": "nope"})
    assert resp.status_code == 401
    assert resp.json() == {"success": False, "message": "Credenciales incorrectas"}


async def test_refresh_requires_token(client):
    resp = await client.post("/api/refresh-token")
    assert resp.status_code == 401


async def test_refresh_ok(client, admin_headers):
    resp = await client.post("/api/refresh-token", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["success"] is True


async def test_logout_blacklists_token(client, admin_headers):
    resp = await client.get("/api/logout", headers=admin_headers)
    assert resp.status_code == 200
    resp2 = await client.post("/api/refresh-token", headers=admin_headers)
    assert resp2.status_code == 401
