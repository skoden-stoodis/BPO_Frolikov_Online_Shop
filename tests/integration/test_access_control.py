from datetime import timedelta

import pytest
from jose import jwt
from sqlalchemy import update

from app.config import settings
from app.models import User
from app.security import _create_token, create_access_token, create_refresh_token

PROTECTED = [
    ("GET", "/api/users/me"),
    ("PUT", "/api/users/me"),
    ("GET", "/api/users/1"),
    ("GET", "/api/addresses"),
    ("POST", "/api/addresses"),
    ("PUT", "/api/addresses/1"),
    ("DELETE", "/api/addresses/1"),
    ("POST", "/api/categories"),
    ("PUT", "/api/categories/1"),
    ("DELETE", "/api/categories/1"),
    ("POST", "/api/products"),
    ("PUT", "/api/products/1"),
    ("DELETE", "/api/products/1"),
    ("GET", "/api/cart"),
    ("POST", "/api/cart/items"),
    ("PUT", "/api/cart/items/1"),
    ("DELETE", "/api/cart/items/1"),
    ("POST", "/api/orders"),
    ("GET", "/api/orders"),
    ("GET", "/api/orders/1"),
    ("PATCH", "/api/orders/1/cancel"),
    ("PATCH", "/api/orders/1/status"),
    ("POST", "/api/products/1/reviews"),
    ("DELETE", "/api/reviews/1"),
    ("GET", "/api/coupons"),
    ("POST", "/api/coupons"),
    ("PATCH", "/api/coupons/1/deactivate"),
    ("GET", "/api/coupons/validate/ABC"),
]

ADMIN_ONLY = [
    ("GET", "/api/users/1"),
    ("POST", "/api/categories"),
    ("PUT", "/api/categories/1"),
    ("DELETE", "/api/categories/1"),
    ("POST", "/api/products"),
    ("PUT", "/api/products/1"),
    ("DELETE", "/api/products/1"),
    ("PATCH", "/api/orders/1/status"),
    ("GET", "/api/coupons"),
    ("POST", "/api/coupons"),
    ("PATCH", "/api/coupons/1/deactivate"),
]

PUBLIC = [
    ("GET", "/api/health"),
    ("GET", "/api/categories"),
    ("GET", "/api/products"),
    ("GET", "/api/products/1"),
    ("GET", "/api/products/1/reviews"),
]


def _kwargs(method):
    return {"json": {}} if method in {"POST", "PUT", "PATCH"} else {}


@pytest.mark.parametrize("method,path", PROTECTED)
async def test_protected_without_token_returns_401(client, method, path):
    r = await client.request(method, path, **_kwargs(method))
    assert r.status_code == 401


@pytest.mark.parametrize("method,path", ADMIN_ONLY)
async def test_admin_only_forbidden_for_customer(client, customer, method, path):
    r = await client.request(method, path, headers=customer.headers, **_kwargs(method))
    assert r.status_code == 403


@pytest.mark.parametrize("method,path", PUBLIC)
async def test_public_endpoints_need_no_token(client, method, path):
    r = await client.request(method, path)
    assert r.status_code not in (401, 403)


async def test_401_has_www_authenticate_header(client):
    r = await client.get("/api/users/me")
    assert r.headers.get("www-authenticate") == "Bearer"


async def test_malformed_token_rejected(client):
    r = await client.get("/api/users/me", headers={"Authorization": "Bearer abc"})
    assert r.status_code == 401


async def test_wrong_auth_scheme_rejected(client, customer):
    token = customer.headers["Authorization"].split()[1]
    r = await client.get("/api/users/me", headers={"Authorization": f"Basic {token}"})
    assert r.status_code == 401


async def test_expired_token_rejected(client, customer):
    token = _create_token(str(customer.id), timedelta(seconds=-10), "access")
    r = await client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


async def test_token_with_wrong_signature_rejected(client, customer):
    token = jwt.encode(
        {"sub": str(customer.id), "type": "access"}, "another-secret", algorithm=settings.algorithm
    )
    r = await client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


async def test_refresh_token_cannot_be_used_as_access(client, customer):
    token = create_refresh_token(customer.id)
    r = await client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


async def test_token_of_nonexistent_user_rejected(client):
    token = create_access_token(999999)
    r = await client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


async def test_deactivated_user_token_rejected(client, customer, session_factory):
    async with session_factory() as s:
        await s.execute(update(User).where(User.id == customer.id).values(is_active=False))
        await s.commit()
    r = await client.get("/api/users/me", headers=customer.headers)
    assert r.status_code == 401


async def test_admin_passes_admin_endpoints(client, admin):
    r = await client.get("/api/coupons", headers=admin.headers)
    assert r.status_code == 200
