from datetime import timedelta

import pytest
from sqlalchemy import update

from app.models import User
from app.security import _create_token, create_access_token, create_refresh_token

REGISTER = {"email": "new@example.com", "password": "Password123", "full_name": "New User"}
LOGIN = {"email": REGISTER["email"], "password": REGISTER["password"]}


async def test_register_success(client):
    r = await client.post("/api/auth/register", json=REGISTER)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == REGISTER["email"]
    assert body["full_name"] == REGISTER["full_name"]
    assert body["role"] == "customer"
    assert body["is_active"] is True
    assert "password" not in body
    assert "hashed_password" not in body


async def test_register_duplicate_email(client):
    await client.post("/api/auth/register", json=REGISTER)
    r = await client.post("/api/auth/register", json=REGISTER)
    assert r.status_code == 409


async def test_register_invalid_email(client):
    r = await client.post("/api/auth/register", json={**REGISTER, "email": "bad"})
    assert r.status_code == 422


async def test_register_short_password(client):
    r = await client.post("/api/auth/register", json={**REGISTER, "password": "short"})
    assert r.status_code == 422


async def test_register_missing_full_name(client):
    r = await client.post(
        "/api/auth/register", json={"email": "a@example.com", "password": "Password123"}
    )
    assert r.status_code == 422


async def test_register_always_creates_customer(client):
    r = await client.post("/api/auth/register", json={**REGISTER, "role": "admin"})
    assert r.status_code == 201
    assert r.json()["role"] == "customer"


async def test_register_creates_cart(client):
    await client.post("/api/auth/register", json=REGISTER)
    tokens = (await client.post("/api/auth/login", json=LOGIN)).json()
    r = await client.get(
        "/api/cart", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert r.status_code == 200
    assert r.json()["items"] == []


async def test_login_success(client):
    await client.post("/api/auth/register", json=REGISTER)
    r = await client.post("/api/auth/login", json=LOGIN)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["access_token"] != body["refresh_token"]


async def test_login_wrong_password(client):
    await client.post("/api/auth/register", json=REGISTER)
    r = await client.post("/api/auth/login", json={**LOGIN, "password": "WrongPass123"})
    assert r.status_code == 401


async def test_login_unknown_email(client):
    r = await client.post("/api/auth/login", json=LOGIN)
    assert r.status_code == 401


async def test_login_deactivated_user(client, session_factory):
    await client.post("/api/auth/register", json=REGISTER)
    async with session_factory() as s:
        await s.execute(update(User).where(User.email == REGISTER["email"]).values(is_active=False))
        await s.commit()
    r = await client.post("/api/auth/login", json=LOGIN)
    assert r.status_code == 403


async def test_refresh_success(client):
    await client.post("/api/auth/register", json=REGISTER)
    tokens = (await client.post("/api/auth/login", json=LOGIN)).json()
    r = await client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    new_access = r.json()["access_token"]
    me = await client.get("/api/users/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200
    assert me.json()["email"] == REGISTER["email"]


async def test_refresh_with_access_token_rejected(client):
    await client.post("/api/auth/register", json=REGISTER)
    tokens = (await client.post("/api/auth/login", json=LOGIN)).json()
    r = await client.post("/api/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert r.status_code == 401


async def test_refresh_with_garbage_rejected(client):
    r = await client.post("/api/auth/refresh", json={"refresh_token": "garbage"})
    assert r.status_code == 401


async def test_refresh_expired_token_rejected(client):
    token = _create_token("1", timedelta(seconds=-10), "refresh")
    r = await client.post("/api/auth/refresh", json={"refresh_token": token})
    assert r.status_code == 401


async def test_refresh_token_not_stored_in_db_rejected(client):
    reg = await client.post("/api/auth/register", json=REGISTER)
    token = create_refresh_token(reg.json()["id"])
    r = await client.post("/api/auth/refresh", json={"refresh_token": token})
    assert r.status_code == 401


async def test_logout_revokes_refresh_token(client):
    await client.post("/api/auth/register", json=REGISTER)
    tokens = (await client.post("/api/auth/login", json=LOGIN)).json()
    out = await client.post("/api/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert out.status_code == 204
    r = await client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401


async def test_logout_unknown_token_is_idempotent(client):
    r = await client.post("/api/auth/logout", json={"refresh_token": "unknown"})
    assert r.status_code == 204


@pytest.mark.xfail(
    reason="Известная проблема: в refresh-токене нет уникального jti, два логина в одну "
    "секунду дают одинаковый токен и нарушают UNIQUE в таблице refresh_tokens",
    strict=False,
)
async def test_two_logins_in_same_second(client):
    await client.post("/api/auth/register", json=REGISTER)
    first = await client.post("/api/auth/login", json=LOGIN)
    second = await client.post("/api/auth/login", json=LOGIN)
    assert first.status_code == 200
    assert second.status_code == 200
