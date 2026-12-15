from decimal import Decimal


async def test_admin_creates_product(client, admin):
    r = await client.post(
        "/api/products",
        json={"name": "Phone", "description": "Nice", "price": "199.99", "stock_quantity": 7},
        headers=admin.headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Phone"
    assert Decimal(str(body["price"])) == Decimal("199.99")
    assert body["stock_quantity"] == 7
    assert body["is_active"] is True


async def test_customer_cannot_create_product(client, customer):
    r = await client.post(
        "/api/products", json={"name": "X", "price": "1.00"}, headers=customer.headers
    )
    assert r.status_code == 403


async def test_create_product_validation(client, admin):
    r = await client.post("/api/products", json={"name": "No price"}, headers=admin.headers)
    assert r.status_code == 422


async def test_get_product_public(client, product):
    r = await client.get(f"/api/products/{product['id']}")
    assert r.status_code == 200
    assert r.json()["id"] == product["id"]


async def test_get_missing_product(client):
    r = await client.get("/api/products/99999")
    assert r.status_code == 404


async def test_inactive_product_hidden_from_get(client, create_product):
    hidden = await create_product(name="Hidden", is_active=False)
    r = await client.get(f"/api/products/{hidden['id']}")
    assert r.status_code == 404


async def test_inactive_product_hidden_from_list(client, create_product):
    await create_product(name="Visible")
    await create_product(name="Hidden", is_active=False)
    r = await client.get("/api/products")
    assert [p["name"] for p in r.json()] == ["Visible"]


async def test_search_is_case_insensitive(client, create_product):
    await create_product(name="Red Phone")
    await create_product(name="Blue Phone")
    await create_product(name="Laptop")
    r = await client.get("/api/products", params={"search": "phone"})
    assert sorted(p["name"] for p in r.json()) == ["Blue Phone", "Red Phone"]


async def test_search_no_match(client, create_product):
    await create_product(name="Laptop")
    r = await client.get("/api/products", params={"search": "zzz"})
    assert r.json() == []


async def test_filter_by_category(client, admin, create_product):
    cat = (await client.post("/api/categories", json={"name": "Phones"}, headers=admin.headers)).json()
    await create_product(name="In category", category_id=cat["id"])
    await create_product(name="Without category")
    r = await client.get("/api/products", params={"category_id": cat["id"]})
    assert [p["name"] for p in r.json()] == ["In category"]


async def test_filter_by_price_range(client, create_product):
    await create_product(name="Cheap", price="5.00")
    await create_product(name="Middle", price="15.00")
    await create_product(name="Expensive", price="25.00")

    r = await client.get("/api/products", params={"min_price": 10})
    assert sorted(p["name"] for p in r.json()) == ["Expensive", "Middle"]

    r = await client.get("/api/products", params={"max_price": 20})
    assert sorted(p["name"] for p in r.json()) == ["Cheap", "Middle"]

    r = await client.get("/api/products", params={"min_price": 10, "max_price": 20})
    assert [p["name"] for p in r.json()] == ["Middle"]


async def test_pagination(client, create_product):
    for i in range(5):
        await create_product(name=f"P{i}")
    first = await client.get("/api/products", params={"limit": 2})
    assert len(first.json()) == 2
    last = await client.get("/api/products", params={"skip": 4, "limit": 2})
    assert len(last.json()) == 1


async def test_pagination_limits_validated(client):
    assert (await client.get("/api/products", params={"limit": 0})).status_code == 422
    assert (await client.get("/api/products", params={"limit": 101})).status_code == 422
    assert (await client.get("/api/products", params={"skip": -1})).status_code == 422


async def test_admin_updates_product(client, admin, product):
    r = await client.put(
        f"/api/products/{product['id']}",
        json={"price": "42.50", "stock_quantity": 99},
        headers=admin.headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert Decimal(str(body["price"])) == Decimal("42.50")
    assert body["stock_quantity"] == 99
    assert body["name"] == product["name"]


async def test_update_missing_product(client, admin):
    r = await client.put("/api/products/99999", json={"name": "X"}, headers=admin.headers)
    assert r.status_code == 404


async def test_admin_deletes_product(client, admin, product):
    r = await client.delete(f"/api/products/{product['id']}", headers=admin.headers)
    assert r.status_code == 204
    assert (await client.get(f"/api/products/{product['id']}")).status_code == 404


async def test_delete_missing_product(client, admin):
    r = await client.delete("/api/products/99999", headers=admin.headers)
    assert r.status_code == 404
