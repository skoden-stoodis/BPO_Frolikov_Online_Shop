import asyncio
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import pytest_asyncio

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://shop_user:shop_password@localhost:5432/online_shop_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from httpx import ASGITransport, AsyncClient
from passlib.context import CryptContext
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.security as security
from app.database import Base, get_db
from app.main import app
from app.models import Cart, User, UserRole

security.pwd_context = CryptContext(schemes=["bcrypt"], bcrypt__rounds=4)


@pytest.fixture(scope="session")
def _ensure_test_db():
    url = make_url(TEST_DATABASE_URL)
    db_name = url.database
    assert db_name and db_name.endswith("_test"), "Тестовая БД должна называться *_test"

    async def _create():
        engine = create_async_engine(
            url.set(database="postgres"), isolation_level="AUTOCOMMIT", poolclass=NullPool
        )
        try:
            async with engine.connect() as conn:
                exists = await conn.scalar(
                    text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db_name}
                )
                if not exists:
                    await conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        finally:
            await engine.dispose()

    try:
        asyncio.run(_create())
    except Exception as exc:
        pytest.exit(
            f"Не удалось подключиться к PostgreSQL ({exc!r}). "
            "Запусти БД: docker compose up -d db",
            returncode=2,
        )


@pytest_asyncio.fixture
async def db_engine(_ensure_test_db):
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(db_engine):
    return async_sessionmaker(db_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def make_user(client, session_factory):
    async def _make(
        email="user@example.com",
        password="Password123",
        full_name="Test User",
        role=UserRole.customer,
    ):
        if role == UserRole.admin:
            async with session_factory() as s:
                user = User(
                    email=email,
                    hashed_password=security.hash_password(password),
                    full_name=full_name,
                    role=role,
                )
                s.add(user)
                await s.flush()
                s.add(Cart(user_id=user.id))
                await s.commit()
                user_id = user.id
        else:
            r = await client.post(
                "/api/auth/register",
                json={"email": email, "password": password, "full_name": full_name},
            )
            assert r.status_code == 201, r.text
            user_id = r.json()["id"]
        token = security.create_access_token(user_id)
        return SimpleNamespace(
            id=user_id,
            email=email,
            password=password,
            headers={"Authorization": f"Bearer {token}"},
        )

    return _make


@pytest_asyncio.fixture
async def customer(make_user):
    return await make_user("customer@example.com")


@pytest_asyncio.fixture
async def other_customer(make_user):
    return await make_user("other@example.com")


@pytest_asyncio.fixture
async def admin(make_user):
    return await make_user("admin@example.com", role=UserRole.admin)


@pytest_asyncio.fixture
async def create_product(client, admin):
    async def _create(name="Phone", price="10.00", stock=5, **extra):
        payload = {"name": name, "price": price, "stock_quantity": stock, **extra}
        r = await client.post("/api/products", json=payload, headers=admin.headers)
        assert r.status_code == 201, r.text
        return r.json()

    return _create


@pytest_asyncio.fixture
async def product(create_product):
    return await create_product()


@pytest_asyncio.fixture
async def address(client, customer):
    r = await client.post(
        "/api/addresses",
        json={"city": "Berlin", "street": "Main St 1", "zip_code": "10115"},
        headers=customer.headers,
    )
    assert r.status_code == 201, r.text
    return r.json()


@pytest_asyncio.fixture
async def add_to_cart(client):
    async def _add(user, product_id, quantity=1):
        r = await client.post(
            "/api/cart/items",
            json={"product_id": product_id, "quantity": quantity},
            headers=user.headers,
        )
        assert r.status_code == 201, r.text
        return r.json()

    return _add


@pytest_asyncio.fixture
async def place_order(client, add_to_cart):
    async def _place(user, address_id, product_id, quantity=1, coupon_code=None):
        await add_to_cart(user, product_id, quantity)
        payload = {"address_id": address_id}
        if coupon_code:
            payload["coupon_code"] = coupon_code
        return await client.post("/api/orders", json=payload, headers=user.headers)

    return _place


@pytest_asyncio.fixture
async def set_order_status(client, admin):
    async def _set(order_id, status):
        r = await client.patch(
            f"/api/orders/{order_id}/status", json={"status": status}, headers=admin.headers
        )
        assert r.status_code == 200, r.text
        return r.json()

    return _set


@pytest_asyncio.fixture
async def stock_of(client):
    async def _stock(product_id):
        r = await client.get(f"/api/products/{product_id}")
        assert r.status_code == 200, r.text
        return r.json()["stock_quantity"]

    return _stock


@pytest_asyncio.fixture
async def make_coupon(client, admin):
    async def _make(code="SALE10", percent=10, days=30, active=True):
        valid_until = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        r = await client.post(
            "/api/coupons",
            json={"code": code, "discount_percent": percent, "valid_until": valid_until},
            headers=admin.headers,
        )
        assert r.status_code == 201, r.text
        coupon = r.json()
        if not active:
            r = await client.patch(
                f"/api/coupons/{coupon['id']}/deactivate", headers=admin.headers
            )
            assert r.status_code == 200, r.text
            coupon = r.json()
        return coupon

    return _make
