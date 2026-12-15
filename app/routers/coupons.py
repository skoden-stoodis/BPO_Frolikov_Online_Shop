from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.models import Coupon, User, as_aware_utc
from app.schemas import CouponCreate, CouponRead, CouponValidateResponse

router = APIRouter(prefix="/api/coupons", tags=["coupons"])


@router.get("", response_model=list[CouponRead], dependencies=[Depends(require_admin)])
async def list_coupons(db: AsyncSession = Depends(get_db)):
    result = await db.scalars(select(Coupon))
    return result.all()


@router.post("", response_model=CouponRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
async def create_coupon(payload: CouponCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(select(Coupon).where(Coupon.code == payload.code))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Coupon code already exists")

    coupon = Coupon(**payload.model_dump())
    db.add(coupon)
    await db.commit()
    await db.refresh(coupon)
    return coupon


@router.patch("/{coupon_id}/deactivate", response_model=CouponRead, dependencies=[Depends(require_admin)])
async def deactivate_coupon(coupon_id: int, db: AsyncSession = Depends(get_db)):
    coupon = await db.get(Coupon, coupon_id)
    if coupon is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found")
    coupon.is_active = False
    await db.commit()
    await db.refresh(coupon)
    return coupon


@router.get("/validate/{code}", response_model=CouponValidateResponse)
async def validate_coupon(code: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    coupon = await db.scalar(select(Coupon).where(Coupon.code == code))
    if coupon is None or not coupon.is_active or as_aware_utc(coupon.valid_until) < datetime.now(timezone.utc):
        return CouponValidateResponse(valid=False, detail="Coupon is invalid or expired")
    return CouponValidateResponse(valid=True, discount_percent=coupon.discount_percent)
