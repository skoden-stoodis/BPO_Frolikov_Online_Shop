from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas import (
    CartItemCreate,
    CouponCreate,
    OrderStatusUpdate,
    RegisterRequest,
    ReviewCreate,
    UserUpdate,
    ProductCreate,
    ProductUpdate,
)


def test_register_valid():
    req = RegisterRequest(email="a@example.com", password="Password123", full_name="Alex")
    assert req.email == "a@example.com"


def test_register_short_password():
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password="short", full_name="A")


def test_register_invalid_email():
    with pytest.raises(ValidationError):
        RegisterRequest(email="not-an-email", password="Password123", full_name="A")


def test_user_update_short_password():
    with pytest.raises(ValidationError):
        UserUpdate(password="short")


@pytest.mark.parametrize("rating", [1, 3, 5])
def test_review_rating_valid(rating):
    assert ReviewCreate(rating=rating).rating == rating


@pytest.mark.parametrize("rating", [0, 6, -1])
def test_review_rating_invalid(rating):
    with pytest.raises(ValidationError):
        ReviewCreate(rating=rating)


def test_cart_item_default_quantity():
    assert CartItemCreate(product_id=1).quantity == 1


@pytest.mark.parametrize("quantity", [0, -3])
def test_cart_item_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        CartItemCreate(product_id=1, quantity=quantity)


@pytest.mark.parametrize("percent", [1, 50, 100])
def test_coupon_percent_valid(percent):
    c = CouponCreate(code="X", discount_percent=percent, valid_until=datetime.now(timezone.utc))
    assert c.discount_percent == percent


@pytest.mark.parametrize("percent", [0, 101, -5])
def test_coupon_percent_invalid(percent):
    with pytest.raises(ValidationError):
        CouponCreate(code="X", discount_percent=percent, valid_until=datetime.now(timezone.utc))


def test_order_status_invalid_value():
    with pytest.raises(ValidationError):
        OrderStatusUpdate(status="teleported")


@pytest.mark.parametrize("price", ["0", "-1"])
def test_product_invalid_price(price):
    with pytest.raises(ValidationError):
        ProductCreate(name="Phone", price=price, stock_quantity=5)


@pytest.mark.parametrize("stock", [-1, -10])
def test_product_invalid_stock(stock):
    with pytest.raises(ValidationError):
        ProductCreate(name="Phone", price="10.00", stock_quantity=stock)


def test_product_update_invalid_price():
    with pytest.raises(ValidationError):
        ProductUpdate(price=0)


def test_product_update_invalid_stock():
    with pytest.raises(ValidationError):
        ProductUpdate(stock_quantity=-1)


@pytest.mark.parametrize("code", ["", "A" * 51])
def test_coupon_invalid_code(code):
    with pytest.raises(ValidationError):
        CouponCreate(
            code=code,
            discount_percent=10,
            valid_until=datetime.now(timezone.utc)
        )