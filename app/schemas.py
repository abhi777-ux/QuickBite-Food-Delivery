"""Request bodies, validated by Pydantic (invalid input returns HTTP 422)."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
PHONE_RE = r"^[6-9]\d{9}$"          # 10-digit Indian mobile number
PINCODE_RE = r"^[1-9]\d{5}$"


class _Stripped(BaseModel):
    """Strip surrounding whitespace from every string field."""

    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


# ---- FR1: accounts, profile, addresses ----
class RegisterIn(_Stripped):
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(pattern=EMAIL_RE, max_length=120)
    phone: str = Field(pattern=PHONE_RE)
    password: str = Field(min_length=6, max_length=128)
    role: Literal["customer", "restaurant", "delivery"] = "customer"
    restaurant_name: str | None = Field(default=None, max_length=80)
    cuisine: str | None = Field(default=None, max_length=40)
    area: str | None = Field(default=None, max_length=60)
    restaurant_address: str | None = Field(default=None, max_length=200)

    @field_validator("email")
    @classmethod
    def _lower(cls, v):
        return v.lower()


class LoginIn(_Stripped):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateIn(_Stripped):
    name: str | None = Field(default=None, min_length=2, max_length=60)
    phone: str | None = Field(default=None, pattern=PHONE_RE)


class AddressIn(_Stripped):
    label: str = Field(min_length=1, max_length=30)
    line: str = Field(min_length=5, max_length=200)
    city: str = Field(min_length=2, max_length=60)
    pincode: str = Field(pattern=PINCODE_RE)
    is_default: bool = False


# ---- FR3: cart ----
class CartAddIn(BaseModel):
    menu_item_id: int
    qty: int = Field(default=1, ge=1, le=20)


class CartQtyIn(BaseModel):
    qty: int = Field(ge=0, le=20)   # 0 removes the item (report TC5); negative is rejected


# ---- FR5: checkout & payment ----
class CheckoutIn(_Stripped):
    address_id: int
    payment_method: Literal["UPI", "CARD", "COD"]
    upi_id: str | None = None
    card_number: str | None = None
    card_expiry: str | None = None
    card_cvv: str | None = None
    card_name: str | None = None


# ---- FR6: menu & restaurant management ----
class MenuItemIn(_Stripped):
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=200)
    category: str = Field(default="Main", min_length=1, max_length=40)
    price: float = Field(gt=0, le=10000)
    is_veg: bool = True
    is_available: bool = True


class MenuItemUpdateIn(_Stripped):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=40)
    price: float | None = Field(default=None, gt=0, le=10000)
    is_veg: bool | None = None
    is_available: bool | None = None


class RestaurantUpdateIn(_Stripped):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    cuisine: str | None = Field(default=None, min_length=2, max_length=40)
    area: str | None = Field(default=None, max_length=60)
    address: str | None = Field(default=None, max_length=200)
    is_open: bool | None = None


# ---- FR7: order handling by restaurant ----
class OrderStatusIn(BaseModel):
    status: Literal["ACCEPTED", "REJECTED", "PREPARING", "READY"]


# ---- FR10: complaints & admin ----
class ComplaintIn(_Stripped):
    order_id: int | None = None
    subject: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=10, max_length=1000)


class ComplaintResolveIn(_Stripped):
    response: str = Field(min_length=3, max_length=1000)


class ActiveIn(BaseModel):
    is_active: bool
