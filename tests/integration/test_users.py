async def test_read_me(client, customer):
    r = await client.get("/api/users/me", headers=customer.headers)
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == customer.id
    assert body["email"] == customer.email
    assert "hashed_password" not in body


async def test_update_full_name(client, customer):
    r = await client.put("/api/users/me", json={"full_name": "New Name"}, headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["full_name"] == "New Name"
    me = await client.get("/api/users/me", headers=customer.headers)
    assert me.json()["full_name"] == "New Name"


async def test_update_password_changes_login(client, customer):
    r = await client.put(
        "/api/users/me", json={"password": "BrandNew123"}, headers=customer.headers
    )
    assert r.status_code == 200
    old = await client.post(
        "/api/auth/login", json={"email": customer.email, "password": customer.password}
    )
    assert old.status_code == 401
    new = await client.post(
        "/api/auth/login", json={"email": customer.email, "password": "BrandNew123"}
    )
    assert new.status_code == 200


async def test_update_short_password_rejected(client, customer):
    r = await client.put("/api/users/me", json={"password": "short"}, headers=customer.headers)
    assert r.status_code == 422


async def test_update_cannot_change_role(client, customer):
    r = await client.put("/api/users/me", json={"role": "admin"}, headers=customer.headers)
    assert r.status_code == 200
    assert r.json()["role"] == "customer"


async def test_admin_reads_any_user(client, admin, customer):
    r = await client.get(f"/api/users/{customer.id}", headers=admin.headers)
    assert r.status_code == 200
    assert r.json()["email"] == customer.email


async def test_customer_cannot_read_other_user(client, customer, other_customer):
    r = await client.get(f"/api/users/{other_customer.id}", headers=customer.headers)
    assert r.status_code == 403


async def test_admin_user_not_found(client, admin):
    r = await client.get("/api/users/99999", headers=admin.headers)
    assert r.status_code == 404
