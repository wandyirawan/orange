from pydantic import BaseModel, field_validator
from typing import Optional, Any
from datetime import datetime


class PromoCreate(BaseModel):
    name: str
    product_id: int
    promo_price: float
    start_date: datetime
    end_date: datetime
    max_qty: int = 0

    @field_validator("promo_price")
    @classmethod
    def promo_price_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("promo_price must be positive")
        return v

    @field_validator("end_date")
    @classmethod
    def end_after_start(cls, v: datetime, info) -> datetime:
        start = info.data.get("start_date")
        if start and v <= start:
            raise ValueError("end_date must be after start_date")
        return v


class PromoUpdate(BaseModel):
    name: Optional[str] = None
    product_id: Optional[int] = None
    promo_price: Optional[float] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    max_qty: Optional[int] = None
    is_active: Optional[bool] = None

    @field_validator("promo_price")
    @classmethod
    def promo_price_positive(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("promo_price must be positive")
        return v


class PromoResponse(BaseModel):
    id: int
    name: str
    product_id: int
    promo_price: float
    start_date: Any
    end_date: Any
    max_qty: int
    used_qty: int
    is_active: bool
    created_at: Any
    updated_at: Any


class PromoListResponse(BaseModel):
    promos: list[PromoResponse]
    total: int


class PromoDisableResponse(BaseModel):
    message: str
    promo_id: int
    is_active: bool
