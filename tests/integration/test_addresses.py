ADDRESS = {"city": "Berlin", "street": "Main St 1", "zip_code": "10115"}


async def test_create_address(client, customer):
    r = await client.post("/api/addresses", json=ADDRESS, headers=customer.headers)
    assert r.status_code == 201
    body = r.json()
    assert body["city"] == "Berlin"
    assert body["is_default"] is False
    assert body["id"]


async def test_create_address_missing_field(client, customer):
    r = await client.post(
        "/api/addresses", json={"city": "Berlin", "zip_code": "10115"}, headers=customer.headers
    )
    assert r.status_code == 422


async def test_list_returns_only_own_addresses(client, customer, other_customer, address):
    await client.post("/api/addresses", json=ADDRESS, headers=other_customer.headers)
    mine = await client.get("/api/addresses", headers=customer.headers)
    theirs = await client.get("/api/addresses", headers=other_customer.headers)
    assert [a["id"] for a in mine.json()] == [address["id"]]
    assert len(theirs.json()) == 1
    assert theirs.json()[0]["id"] != address["id"]


async def test_update_own_address(client, customer, address):
    r = await client.put(
        f"/api/addresses/{address['id']}",
        json={"city": "Hamburg", "is_default": True},
        headers=customer.headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["city"] == "Hamburg"
    assert body["is_default"] is True
    assert body["street"] == address["street"]


async def test_update_foreign_address_not_found(client, other_customer, address):
    r = await client.put(
        f"/api/addresses/{address['id']}", json={"city": "Hacked"}, headers=other_customer.headers
    )
    assert r.status_code == 404


async def test_update_missing_address(client, customer):
    r = await client.put("/api/addresses/99999", json={"city": "X"}, headers=customer.headers)
    assert r.status_code == 404


async def test_delete_own_address(client, customer, address):
    r = await client.delete(f"/api/addresses/{address['id']}", headers=customer.headers)
    assert r.status_code == 204
    left = await client.get("/api/addresses", headers=customer.headers)
    assert left.json() == []


async def test_delete_foreign_address_not_found(client, customer, other_customer, address):
    r = await client.delete(f"/api/addresses/{address['id']}", headers=other_customer.headers)
    assert r.status_code == 404
    still = await client.get("/api/addresses", headers=customer.headers)
    assert len(still.json()) == 1


async def test_creating_default_address_unsets_previous(client, customer, address):
    r = await client.post(
        "/api/addresses",
        json={**ADDRESS, "is_default": True},
        headers=customer.headers,
    )
    assert r.status_code == 201
    addresses = (await client.get("/api/addresses", headers=customer.headers)).json()
    defaults = [a for a in addresses if a["is_default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == r.json()["id"]


async def test_updating_default_address_unsets_previous(client, customer, address):
    r = await client.post(
        "/api/addresses",
        json={**ADDRESS, "is_default": True},
        headers=customer.headers,
    )
    assert r.status_code == 201
    second_id = r.json()["id"]
    r = await client.put(
        f"/api/addresses/{address['id']}",
        json={"is_default": True},
        headers=customer.headers,
    )
    assert r.status_code == 200
    addresses = (await client.get("/api/addresses", headers=customer.headers)).json()
    defaults = [a for a in addresses if a["is_default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == address["id"]
    assert second_id != address["id"]