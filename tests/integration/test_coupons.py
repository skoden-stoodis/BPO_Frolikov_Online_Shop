from datetime import datetime, timedelta, timezone


def _future():
    return (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()


async def test_admin_creates_coupon(client, admin):
    r = await client.post(
        "/api/coupons",
        json={"code": "SALE20", "discount_percent": 20, "valid_until": _future()},
        headers=admin.headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["code"] == "SALE20"
    assert body["discount_percent"] == 20
    assert body["is_active"] is True


async def test_duplicate_coupon_code(client, admin, make_coupon):
    await make_coupon("DUP")
    r = await client.post(
        "/api/coupons",
        json={"code": "DUP", "discount_percent": 5, "valid_until": _future()},
        headers=admin.headers,
    )
    assert r.status_code == 409


async def test_coupon_percent_out_of_range(client, admin):
    for percent in (0, 101):
        r = await client.post(
            "/api/coupons",
            json={"code": f"C{percent}", "discount_percent": percent, "valid_until": _future()},
            headers=admin.headers,
        )
        assert r.status_code == 422


async def test_customer_cannot_create_coupon(client, customer):
    r = await client.post(
        "/api/coupons",
        json={"code": "X", "discount_percent": 10, "valid_until": _future()},
        headers=customer.headers,
    )
    assert r.status_code == 403


async def test_admin_lists_coupons(client, admin, make_coupon):
    await make_coupon("A")
    await make_coupon("B")
    r = await client.get("/api/coupons", headers=admin.headers)
    assert r.status_code == 200
    assert sorted(c["code"] for c in r.json()) == ["A", "B"]


async def test_customer_cannot_list_coupons(client, customer):
    r = await client.get("/api/coupons", headers=customer.headers)
    assert r.status_code == 403


async def test_admin_deactivates_coupon(client, admin, make_coupon):
    coupon = await make_coupon("OFF")
    r = await client.patch(f"/api/coupons/{coupon['id']}/deactivate", headers=admin.headers)
    assert r.status_code == 200
    assert r.json()["is_active"] is False


async def test_deactivate_missing_coupon(client, admin):
    r = await client.patch("/api/coupons/99999/deactivate", headers=admin.headers)
    assert r.status_code == 404


async def test_validate_valid_coupon(client, customer, make_coupon):
    await make_coupon("GOOD", percent=15)
    r = await client.get("/api/coupons/validate/GOOD", headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["valid"] is True
    assert r.json()["discount_percent"] == 15


async def test_validate_unknown_coupon(client, customer):
    r = await client.get("/api/coupons/validate/NOPE", headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["valid"] is False


async def test_validate_expired_coupon(client, customer, make_coupon):
    await make_coupon("OLD", days=-1)
    r = await client.get("/api/coupons/validate/OLD", headers=customer.headers)
    assert r.json()["valid"] is False


async def test_validate_deactivated_coupon(client, customer, make_coupon):
    await make_coupon("OFF", active=False)
    r = await client.get("/api/coupons/validate/OFF", headers=customer.headers)
    assert r.json()["valid"] is False
