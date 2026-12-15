from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Cart, CartItem, Product, User
from app.schemas import CartItemCreate, CartItemUpdate, CartRead

router = APIRouter(prefix="/api/cart", tags=["cart"])


async def _get_or_create_cart(user: User, db: AsyncSession) -> Cart:
    cart = await db.scalar(select(Cart).where(Cart.user_id == user.id))
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        await db.commit()
        await db.refresh(cart)
    return cart


@router.get("", response_model=CartRead)
async def view_cart(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    cart = await _get_or_create_cart(current_user, db)
    await db.refresh(cart, attribute_names=["items"])
    return cart


@router.post("/items", response_model=CartRead, status_code=status.HTTP_201_CREATED)
async def add_item(
    payload: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    product = await db.get(Product, payload.product_id)
    if product is None or not product.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    cart = await _get_or_create_cart(current_user, db)
    existing_item = await db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.product_id == payload.product_id
        )
    )

    current_quantity = existing_item.quantity if existing_item else 0

    if product.stock_quantity < current_quantity + payload.quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Not enough stock"
        )

    if existing_item:
        existing_item.quantity += payload.quantity
    else:
        db.add(CartItem(
            cart_id=cart.id,
            product_id=payload.product_id,
            quantity=payload.quantity
        ))

    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    return cart


@router.put("/items/{item_id}", response_model=CartRead)
async def update_item(
    item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cart = await _get_or_create_cart(current_user, db)
    item = await db.get(CartItem, item_id)
    if item is None or item.cart_id != cart.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    item.quantity = payload.quantity
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    return cart


@router.delete("/items/{item_id}", response_model=CartRead)
async def remove_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cart = await _get_or_create_cart(current_user, db)
    item = await db.get(CartItem, item_id)
    if item is None or item.cart_id != cart.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    await db.delete(item)
    await db.commit()
    await db.refresh(cart, attribute_names=["items"])
    return cart
