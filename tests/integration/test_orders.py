from decimal import Decimal


def D(value):
    return Decimal(str(value))


async def test_checkout_success(client, customer, address, product, add_to_cart, stock_of):
    await add_to_cart(customer, product["id"], 2)
    r = await client.post("/api/orders", json={"address_id": address["id"]}, headers=customer.headers)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "pending"
    assert D(body["total_price"]) == D("20.00")
    assert body["coupon_code"] is None
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 2
    assert D(body["items"][0]["price_at_purchase"]) == D("10.00")
    assert await stock_of(product["id"]) == 3


async def test_checkout_clears_cart(client, customer, address, product, place_order):
    await place_order(customer, address["id"], product["id"], 1)
    cart = await client.get("/api/cart", headers=customer.headers)
    assert cart.json()["items"] == []


async def test_checkout_with_coupon_applies_discount(
    client, customer, address, product, place_order, make_coupon
):
    await make_coupon("SALE10", percent=10)
    r = await place_order(customer, address["id"], product["id"], 2, coupon_code="SALE10")
    assert r.status_code == 201
    assert D(r.json()["total_price"]) == D("18.00")
    assert r.json()["coupon_code"] == "SALE10"


async def test_checkout_unknown_coupon(client, customer, address, product, place_order):
    r = await place_order(customer, address["id"], product["id"], 1, coupon_code="NOPE")
    assert r.status_code == 400


async def test_checkout_expired_coupon(client, customer, address, product, place_order, make_coupon):
    await make_coupon("OLD", days=-1)
    r = await place_order(customer, address["id"], product["id"], 1, coupon_code="OLD")
    assert r.status_code == 400


async def test_checkout_deactivated_coupon(client, customer, address, product, place_order, make_coupon):
    await make_coupon("OFF", active=False)
    r = await place_order(customer, address["id"], product["id"], 1, coupon_code="OFF")
    assert r.status_code == 400


async def test_checkout_empty_cart(client, customer, address):
    r = await client.post("/api/orders", json={"address_id": address["id"]}, headers=customer.headers)
    assert r.status_code == 400


async def test_checkout_foreign_address(client, customer, other_customer, address, product, place_order):
    r = await place_order(other_customer, address["id"], product["id"], 1)
    assert r.status_code == 404


async def test_checkout_missing_address(client, customer, product, place_order):
    r = await place_order(customer, 99999, product["id"], 1)
    assert r.status_code == 404


async def test_checkout_not_enough_stock_keeps_stock(
    client, admin, customer, address, product, add_to_cart, stock_of
):
    await add_to_cart(customer, product["id"], 3)
    await client.put(
        f"/api/products/{product['id']}", json={"stock_quantity": 1}, headers=admin.headers
    )
    r = await client.post("/api/orders", json={"address_id": address["id"]}, headers=customer.headers)
    assert r.status_code == 400
    assert await stock_of(product["id"]) == 1


async def test_checkout_is_atomic(
    client, admin, customer, address, create_product, add_to_cart, stock_of
):
    ok = await create_product(name="Ok", stock=10)
    bad = await create_product(name="Bad", stock=10)
    await add_to_cart(customer, ok["id"], 2)
    await add_to_cart(customer, bad["id"], 2)
    await client.put(
        f"/api/products/{bad['id']}", json={"stock_quantity": 0}, headers=admin.headers
    )
    r = await client.post("/api/orders", json={"address_id": address["id"]}, headers=customer.headers)
    assert r.status_code == 400
    assert await stock_of(ok["id"]) == 10
    cart = await client.get("/api/cart", headers=customer.headers)
    assert len(cart.json()["items"]) == 2


async def test_checkout_inactive_product(client, admin, customer, address, product, add_to_cart):
    await add_to_cart(customer, product["id"], 1)
    await client.put(
        f"/api/products/{product['id']}", json={"is_active": False}, headers=admin.headers
    )
    r = await client.post("/api/orders", json={"address_id": address["id"]}, headers=customer.headers)
    assert r.status_code == 400


async def test_price_is_fixed_at_purchase(client, admin, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await client.put(
        f"/api/products/{product['id']}", json={"price": "99.00"}, headers=admin.headers
    )
    r = await client.get(f"/api/orders/{order['id']}", headers=customer.headers)
    assert D(r.json()["items"][0]["price_at_purchase"]) == D("10.00")
    assert D(r.json()["total_price"]) == D("10.00")


async def test_list_my_orders_only_own(
    client, customer, other_customer, address, product, place_order
):
    await place_order(customer, address["id"], product["id"], 1)
    mine = await client.get("/api/orders", headers=customer.headers)
    theirs = await client.get("/api/orders", headers=other_customer.headers)
    assert len(mine.json()) == 1
    assert theirs.json() == []


async def test_get_own_order(client, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    r = await client.get(f"/api/orders/{order['id']}", headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["id"] == order["id"]


async def test_get_foreign_order_not_found(
    client, customer, other_customer, address, product, place_order
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    r = await client.get(f"/api/orders/{order['id']}", headers=other_customer.headers)
    assert r.status_code == 404


async def test_admin_can_get_any_order(client, admin, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    r = await client.get(f"/api/orders/{order['id']}", headers=admin.headers)
    assert r.status_code == 200


async def test_get_missing_order(client, customer):
    r = await client.get("/api/orders/99999", headers=customer.headers)
    assert r.status_code == 404


async def test_cancel_pending_order_restores_stock(
    client, customer, address, product, place_order, stock_of
):
    order = (await place_order(customer, address["id"], product["id"], 2)).json()
    assert await stock_of(product["id"]) == 3
    r = await client.patch(f"/api/orders/{order['id']}/cancel", headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"
    assert await stock_of(product["id"]) == 5


async def test_cancel_twice_rejected(client, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await client.patch(f"/api/orders/{order['id']}/cancel", headers=customer.headers)
    r = await client.patch(f"/api/orders/{order['id']}/cancel", headers=customer.headers)
    assert r.status_code == 400


async def test_cancel_paid_order_rejected(
    client, customer, address, product, place_order, set_order_status
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await set_order_status(order["id"], "paid")
    r = await client.patch(f"/api/orders/{order['id']}/cancel", headers=customer.headers)
    assert r.status_code == 400


async def test_cancel_foreign_order_not_found(
    client, customer, other_customer, address, product, place_order
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    r = await client.patch(f"/api/orders/{order['id']}/cancel", headers=other_customer.headers)
    assert r.status_code == 404


async def test_admin_updates_status(client, admin, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    for status in ("paid", "shipped", "delivered"):
        r = await client.patch(
            f"/api/orders/{order['id']}/status", json={"status": status}, headers=admin.headers
        )
        assert r.status_code == 200
        assert r.json()["status"] == status


async def test_customer_cannot_update_status(client, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    r = await client.patch(
        f"/api/orders/{order['id']}/status", json={"status": "paid"}, headers=customer.headers
    )
    assert r.status_code == 403


async def test_update_status_invalid_value(client, admin, customer, address, product, place_order):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    r = await client.patch(
        f"/api/orders/{order['id']}/status", json={"status": "teleported"}, headers=admin.headers
    )
    assert r.status_code == 422


async def test_update_status_missing_order(client, admin):
    r = await client.patch(
        "/api/orders/99999/status", json={"status": "paid"}, headers=admin.headers
    )
    assert r.status_code == 404


async def test_admin_cancel_order_restores_stock(
    client, admin, customer, address, product, place_order, stock_of, set_order_status
):
    order = (await place_order(customer, address["id"], product["id"], 2)).json()
    assert await stock_of(product["id"]) == 3
    await set_order_status(order["id"], "cancelled")
    assert await stock_of(product["id"]) == 5


async def test_admin_cannot_restore_stock_twice(
    client, admin, customer, address, product, place_order, stock_of, set_order_status
):
    order = (await place_order(customer, address["id"], product["id"], 2)).json()
    await set_order_status(order["id"], "cancelled")
    await set_order_status(order["id"], "cancelled")
    assert await stock_of(product["id"]) == 5