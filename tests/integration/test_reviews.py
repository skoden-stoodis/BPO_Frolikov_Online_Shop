async def _review(client, user, product_id, rating=5, comment="Great"):
    return await client.post(
        f"/api/products/{product_id}/reviews",
        json={"rating": rating, "comment": comment},
        headers=user.headers,
    )


async def test_list_reviews_public_empty(client, product):
    r = await client.get(f"/api/products/{product['id']}/reviews")
    assert r.status_code == 200
    assert r.json() == []


async def test_review_without_purchase_forbidden(client, customer, product):
    r = await _review(client, customer, product["id"])
    assert r.status_code == 403


async def test_review_with_pending_order_forbidden(
    client, customer, address, product, place_order
):
    await place_order(customer, address["id"], product["id"], 1)
    r = await _review(client, customer, product["id"])
    assert r.status_code == 403


async def test_review_with_cancelled_order_forbidden(
    client, customer, address, product, place_order
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await client.patch(f"/api/orders/{order['id']}/cancel", headers=customer.headers)
    r = await _review(client, customer, product["id"])
    assert r.status_code == 403


async def test_review_after_purchase(
    client, customer, address, product, place_order, set_order_status
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await set_order_status(order["id"], "paid")
    r = await _review(client, customer, product["id"], rating=4, comment="Good")
    assert r.status_code == 201
    body = r.json()
    assert body["rating"] == 4
    assert body["comment"] == "Good"
    assert body["user_id"] == customer.id

    listing = await client.get(f"/api/products/{product['id']}/reviews")
    assert len(listing.json()) == 1


async def test_duplicate_review_rejected(
    client, customer, address, product, place_order, set_order_status
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await set_order_status(order["id"], "delivered")
    assert (await _review(client, customer, product["id"])).status_code == 201
    assert (await _review(client, customer, product["id"])).status_code == 409


async def test_review_invalid_rating(client, customer, product):
    for rating in (0, 6):
        r = await _review(client, customer, product["id"], rating=rating)
        assert r.status_code == 422


async def test_review_missing_product(client, customer):
    r = await _review(client, customer, 99999)
    assert r.status_code == 404


async def test_review_other_user_purchase_does_not_count(
    client, customer, other_customer, address, product, place_order, set_order_status
):
    order = (await place_order(customer, address["id"], product["id"], 1)).json()
    await set_order_status(order["id"], "paid")
    r = await _review(client, other_customer, product["id"])
    assert r.status_code == 403


async def _make_review(client, user, address, product, place_order, set_order_status):
    order = (await place_order(user, address["id"], product["id"], 1)).json()
    await set_order_status(order["id"], "paid")
    return (await _review(client, user, product["id"])).json()


async def test_owner_deletes_review(
    client, customer, address, product, place_order, set_order_status
):
    review = await _make_review(client, customer, address, product, place_order, set_order_status)
    r = await client.delete(f"/api/reviews/{review['id']}", headers=customer.headers)
    assert r.status_code == 204
    listing = await client.get(f"/api/products/{product['id']}/reviews")
    assert listing.json() == []


async def test_other_customer_cannot_delete_review(
    client, customer, other_customer, address, product, place_order, set_order_status
):
    review = await _make_review(client, customer, address, product, place_order, set_order_status)
    r = await client.delete(f"/api/reviews/{review['id']}", headers=other_customer.headers)
    assert r.status_code == 403


async def test_admin_deletes_any_review(
    client, admin, customer, address, product, place_order, set_order_status
):
    review = await _make_review(client, customer, address, product, place_order, set_order_status)
    r = await client.delete(f"/api/reviews/{review['id']}", headers=admin.headers)
    assert r.status_code == 204


async def test_delete_missing_review(client, customer):
    r = await client.delete("/api/reviews/99999", headers=customer.headers)
    assert r.status_code == 404
