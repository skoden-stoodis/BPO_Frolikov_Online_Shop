async def test_list_is_public_and_empty_at_start(client):
    r = await client.get("/api/categories")
    assert r.status_code == 200
    assert r.json() == []


async def test_admin_creates_category(client, admin):
    r = await client.post("/api/categories", json={"name": "Electronics"}, headers=admin.headers)
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Electronics"
    assert body["parent_id"] is None


async def test_admin_creates_subcategory(client, admin):
    parent = (
        await client.post("/api/categories", json={"name": "Electronics"}, headers=admin.headers)
    ).json()
    r = await client.post(
        "/api/categories", json={"name": "Phones", "parent_id": parent["id"]}, headers=admin.headers
    )
    assert r.status_code == 201
    assert r.json()["parent_id"] == parent["id"]


async def test_customer_cannot_create_category(client, customer):
    r = await client.post("/api/categories", json={"name": "Hack"}, headers=customer.headers)
    assert r.status_code == 403


async def test_create_category_requires_name(client, admin):
    r = await client.post("/api/categories", json={}, headers=admin.headers)
    assert r.status_code == 422


async def test_list_shows_created_categories(client, admin):
    await client.post("/api/categories", json={"name": "A"}, headers=admin.headers)
    await client.post("/api/categories", json={"name": "B"}, headers=admin.headers)
    r = await client.get("/api/categories")
    assert sorted(c["name"] for c in r.json()) == ["A", "B"]


async def test_admin_updates_category(client, admin):
    cat = (await client.post("/api/categories", json={"name": "Old"}, headers=admin.headers)).json()
    r = await client.put(f"/api/categories/{cat['id']}", json={"name": "New"}, headers=admin.headers)
    assert r.status_code == 200
    assert r.json()["name"] == "New"


async def test_update_missing_category(client, admin):
    r = await client.put("/api/categories/99999", json={"name": "X"}, headers=admin.headers)
    assert r.status_code == 404


async def test_admin_deletes_category(client, admin):
    cat = (await client.post("/api/categories", json={"name": "Temp"}, headers=admin.headers)).json()
    r = await client.delete(f"/api/categories/{cat['id']}", headers=admin.headers)
    assert r.status_code == 204
    assert (await client.get("/api/categories")).json() == []


async def test_delete_missing_category(client, admin):
    r = await client.delete("/api/categories/99999", headers=admin.headers)
    assert r.status_code == 404
