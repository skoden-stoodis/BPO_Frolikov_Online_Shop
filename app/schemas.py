from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import OrderStatus, UserRole


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=8)


class AddressBase(BaseModel):
    city: str
    street: str
    zip_code: str
    is_default: bool = False


class AddressCreate(AddressBase):
    pass


class AddressUpdate(BaseModel):
    city: Optional[str] = None
    street: Optional[str] = None
    zip_code: Optional[str] = None
    is_default: Optional[bool] = None


class AddressRead(AddressBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CategoryBase(BaseModel):
    name: str
    parent_id: Optional[int] = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None


class CategoryRead(CategoryBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ProductBase(BaseModel):
    name: str
    description: str = ""
    price: Decimal = Field(gt=0)
    stock_quantity: int = Field(default=0, ge=0)
    category_id: Optional[int] = None
    is_active: bool = True


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[Decimal] = Field(default=None, gt=0)
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    category_id: Optional[int] = None
    is_active: Optional[bool] = None


class ProductRead(ProductBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class CartItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, default=1)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)


class CartItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    quantity: int


class CartRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    items: list[CartItemRead]


class OrderCreate(BaseModel):
    address_id: int
    coupon_code: Optional[str] = None


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    product_id: int
    quantity: int
    price_at_purchase: Decimal


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: OrderStatus
    total_price: Decimal
    coupon_code: Optional[str]
    created_at: datetime
    items: list[OrderItemRead]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = ""


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    rating: int
    comment: str
    created_at: datetime


class CouponCreate(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    discount_percent: int = Field(gt=0, le=100)
    valid_until: datetime


class CouponRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    discount_percent: int
    valid_until: datetime
    is_active: bool


class CouponValidateResponse(BaseModel):
    valid: bool
    discount_percent: int = 0
    detail: Optional[str] = None
