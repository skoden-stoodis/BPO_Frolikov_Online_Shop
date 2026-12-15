from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Address, Cart, Coupon, Order, OrderItem, OrderStatus, Product, User, UserRole, as_aware_utc
from app.schemas import OrderCreate, OrderRead, OrderStatusUpdate

router = APIRouter(prefix="/api/orders", tags=["orders"])


async def _restore_order_stock(order: Order, db: AsyncSession):
    await db.refresh(order, attribute_names=["items"])

    for item in order.items:
        product = await db.get(Product, item.product_id)
        if product:
            product.stock_quantity += item.quantity


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def checkout(
    payload: OrderCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    address = await db.get(Address, payload.address_id)
    if address is None or address.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    cart = await db.scalar(select(Cart).where(Cart.user_id == current_user.id))
    if cart is not None:
        await db.refresh(cart, attribute_names=["items"])
    if cart is None or not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")

    discount_percent = 0
    if payload.coupon_code:
        coupon = await db.scalar(select(Coupon).where(Coupon.code == payload.coupon_code))
        if coupon is None or not coupon.is_active or as_aware_utc(coupon.valid_until) < datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon is invalid or expired")
        discount_percent = coupon.discount_percent

    order_items: list[OrderItem] = []
    total = 0.0
    for item in cart.items:
        product = await db.get(Product, item.product_id)
        if product is None or not product.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Product {item.product_id} is unavailable")
        if product.stock_quantity < item.quantity:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Not enough stock for {product.name}")

        product.stock_quantity -= item.quantity
        total += float(product.price) * item.quantity
        order_items.append(OrderItem(product_id=product.id, quantity=item.quantity, price_at_purchase=product.price))

    total_price = round(total * (1 - discount_percent / 100), 2)

    order = Order(
        user_id=current_user.id,
        address_id=address.id,
        status=OrderStatus.pending,
        total_price=total_price,
        coupon_code=payload.coupon_code,
        items=order_items,
    )
    db.add(order)

    for item in list(cart.items):
        await db.delete(item)

    await db.commit()
    await db.refresh(order, attribute_names=["items"])
    return order


@router.get("", response_model=list[OrderRead])
async def list_my_orders(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.scalars(
        select(Order).where(Order.user_id == current_user.id).order_by(Order.created_at.desc())
    )
    orders = result.all()
    for order in orders:
        await db.refresh(order, attribute_names=["items"])
    return orders


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(order_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    order = await db.get(Order, order_id)
    if order is None or (order.user_id != current_user.id and current_user.role != UserRole.admin):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    await db.refresh(order, attribute_names=["items"])
    return order



@router.patch("/{order_id}/cancel", response_model=OrderRead)
async def cancel_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    order = await db.get(Order, order_id)
    if order is None or order.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    if order.status != OrderStatus.pending:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending orders can be cancelled"
        )

    await _restore_order_stock(order, db)
    order.status = OrderStatus.cancelled

    await db.commit()
    await db.refresh(order, attribute_names=["items"])
    return order



@router.patch("/{order_id}/status", response_model=OrderRead, dependencies=[Depends(require_admin)])
async def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db)
):
    order = await db.get(Order, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    if order.status == OrderStatus.cancelled and payload.status != OrderStatus.cancelled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled orders cannot be reactivated"
        )

    if payload.status == OrderStatus.cancelled and order.status != OrderStatus.cancelled:
        await _restore_order_stock(order, db)

    order.status = payload.status

    await db.commit()
    await db.refresh(order, attribute_names=["items"])
    return order

