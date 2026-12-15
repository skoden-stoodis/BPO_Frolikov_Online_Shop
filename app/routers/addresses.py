from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Address, User
from app.schemas import AddressCreate, AddressRead, AddressUpdate

router = APIRouter(prefix="/api/addresses", tags=["addresses"])


async def _get_own_address(address_id: int, current_user: User, db: AsyncSession) -> Address:
    address = await db.get(Address, address_id)
    if address is None or address.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    return address


@router.get("", response_model=list[AddressRead])
async def list_addresses(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.scalars(select(Address).where(Address.user_id == current_user.id))
    return result.all()


@router.post("", response_model=AddressRead, status_code=status.HTTP_201_CREATED)
async def create_address(
    payload: AddressCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.is_default:
        result = await db.scalars(
            select(Address).where(
                Address.user_id == current_user.id,
                Address.is_default.is_(True)
            )
        )
        for existing in result.all():
            existing.is_default = False

    address = Address(user_id=current_user.id, **payload.model_dump())
    db.add(address)
    await db.commit()
    await db.refresh(address)
    return address


@router.put("/{address_id}", response_model=AddressRead)
async def update_address(
    address_id: int,
    payload: AddressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    address = await _get_own_address(address_id, current_user, db)

    if payload.is_default is True:
        result = await db.scalars(
            select(Address).where(
                Address.user_id == current_user.id,
                Address.is_default.is_(True),
                Address.id != address.id
            )
        )
        for existing in result.all():
            existing.is_default = False

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(address, field, value)
    await db.commit()
    await db.refresh(address)
    return address


@router.delete("/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_address(
    address_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    address = await _get_own_address(address_id, current_user, db)
    await db.delete(address)
    await db.commit()
    return None
