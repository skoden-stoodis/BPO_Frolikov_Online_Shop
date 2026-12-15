async def test_cart_empty_at_start(client, customer):
    r = await client.get("/api/cart", headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["items"] == []


async def test_add_item(client, customer, product):
    r = await client.post(
        "/api/cart/items",
        json={"product_id": product["id"], "quantity": 2},
        headers=customer.headers,
    )
    assert r.status_code == 201
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["product_id"] == product["id"]
    assert items[0]["quantity"] == 2


async def test_add_same_product_sums_quantity(client, customer, product, add_to_cart):
    await add_to_cart(customer, product["id"], 1)
    cart = await add_to_cart(customer, product["id"], 2)
    assert len(cart["items"]) == 1
    assert cart["items"][0]["quantity"] == 3


async def test_add_same_product_exceeding_stock(client, customer, product, add_to_cart):
    await add_to_cart(customer, product["id"], 3)
    r = await client.post(
        "/api/cart/items",
        json={"product_id": product["id"], "quantity": 3},
        headers=customer.headers,
    )
    assert r.status_code == 400


async def test_add_more_than_stock(client, customer, product):
    r = await client.post(
        "/api/cart/items",
        json={"product_id": product["id"], "quantity": product["stock_quantity"] + 1},
        headers=customer.headers,
    )
    assert r.status_code == 400


async def test_add_missing_product(client, customer):
    r = await client.post(
        "/api/cart/items", json={"product_id": 99999, "quantity": 1}, headers=customer.headers
    )
    assert r.status_code == 404


async def test_add_inactive_product(client, customer, create_product):
    hidden = await create_product(name="Hidden", is_active=False)
    r = await client.post(
        "/api/cart/items", json={"product_id": hidden["id"], "quantity": 1}, headers=customer.headers
    )
    assert r.status_code == 404


async def test_add_invalid_quantity(client, customer, product):
    for qty in (0, -1):
        r = await client.post(
            "/api/cart/items",
            json={"product_id": product["id"], "quantity": qty},
            headers=customer.headers,
        )
        assert r.status_code == 422


async def test_update_item_quantity(client, customer, product, add_to_cart):
    cart = await add_to_cart(customer, product["id"], 1)
    item_id = cart["items"][0]["id"]
    r = await client.put(
        f"/api/cart/items/{item_id}", json={"quantity": 4}, headers=customer.headers
    )
    assert r.status_code == 200
    assert r.json()["items"][0]["quantity"] == 4


async def test_update_item_invalid_quantity(client, customer, product, add_to_cart):
    cart = await add_to_cart(customer, product["id"], 1)
    r = await client.put(
        f"/api/cart/items/{cart['items'][0]['id']}", json={"quantity": 0}, headers=customer.headers
    )
    assert r.status_code == 422


async def test_update_missing_item(client, customer):
    r = await client.put("/api/cart/items/99999", json={"quantity": 1}, headers=customer.headers)
    assert r.status_code == 404


async def test_remove_item(client, customer, product, add_to_cart):
    cart = await add_to_cart(customer, product["id"], 1)
    r = await client.delete(f"/api/cart/items/{cart['items'][0]['id']}", headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["items"] == []


async def test_remove_missing_item(client, customer):
    r = await client.delete("/api/cart/items/99999", headers=customer.headers)
    assert r.status_code == 404


async def test_cannot_touch_foreign_cart_item(client, customer, other_customer, product, add_to_cart):
    cart = await add_to_cart(customer, product["id"], 1)
    item_id = cart["items"][0]["id"]
    upd = await client.put(
        f"/api/cart/items/{item_id}", json={"quantity": 3}, headers=other_customer.headers
    )
    rem = await client.delete(f"/api/cart/items/{item_id}", headers=other_customer.headers)
    assert upd.status_code == 404
    assert rem.status_code == 404
    mine = await client.get("/api/cart", headers=customer.headers)
    assert mine.json()["items"][0]["quantity"] == 1


async def test_carts_are_isolated(client, customer, other_customer, product, add_to_cart):
    await add_to_cart(customer, product["id"], 1)
    r = await client.get("/api/cart", headers=other_customer.headers)
    assert r.json()["items"] == []
