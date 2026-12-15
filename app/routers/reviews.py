from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Order, OrderItem, OrderStatus, Product, Review, User, UserRole
from app.schemas import ReviewCreate, ReviewRead

router = APIRouter(tags=["reviews"])


@router.get("/api/products/{product_id}/reviews", response_model=list[ReviewRead])
async def list_reviews(product_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.scalars(select(Review).where(Review.product_id == product_id))
    return result.all()


@router.post("/api/products/{product_id}/reviews", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
async def create_review(
    product_id: int,
    payload: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    product = await db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    purchased = await db.scalar(
        select(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.user_id == current_user.id,
            OrderItem.product_id == product_id,
            Order.status.in_([OrderStatus.paid, OrderStatus.shipped, OrderStatus.delivered]),
        )
    )
    if purchased is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only review products you have purchased")

    existing = await db.scalar(
        select(Review).where(Review.product_id == product_id, Review.user_id == current_user.id)
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already reviewed this product")

    review = Review(product_id=product_id, user_id=current_user.id, **payload.model_dump())
    db.add(review)
    await db.commit()
    await db.refresh(review)
    return review


@router.delete("/api/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(review_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    review = await db.get(Review, review_id)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    if review.user_id != current_user.id and current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not allowed to delete this review")

    await db.delete(review)
    await db.commit()
    return None
