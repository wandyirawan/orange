from pydantic import BaseModel
from typing import Optional, List, Any

class OrderItemCreate(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    discount_amount: float = 0.0
    tax_rate: float = 0.0
    notes: Optional[str] = None
    promo_id: Optional[int] = None

    @property
    def line_total(self) -> float:
        return (self.unit_price * self.quantity) - self.discount_amount

class OrderCreate(BaseModel):
    channel: str
    customer_id: str
    customer_name: str
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    billing_address: str
    shipping_address: str
    items: List[OrderItemCreate]
    subtotal: float
    tax_amount: float = 0.0
    total_amount: float
    currency: str = "IDR"
    payment_method: Optional[str] = None
    payment_reference: Optional[str] = None
    notes: Optional[str] = None
    allow_below_cost: bool = False

class OrderResponse(BaseModel):
    order_number: str
    status: str
    total_amount: float
    created_at: Any  # will be datetime

class OrderDetailResponse(BaseModel):
    id: int
    order_number: str
    channel: str
    customer_id: str
    customer_name: str
    customer_email: Optional[str]
    customer_phone: Optional[str]
    billing_address: str
    shipping_address: str
    subtotal: float
    tax_amount: float
    total_amount: float
    currency: str
    status: str
    payment_status: str
    payment_method: Optional[str]
    payment_reference: Optional[str]
    notes: Optional[str]
    created_at: Any
    updated_at: Any
    items: List[OrderItemCreate]

class ErrorResponse(BaseModel):
    detail: str
