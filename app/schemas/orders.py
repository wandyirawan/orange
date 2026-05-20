from pydantic import BaseModel
from typing import List, Optional, Any

class OrderItemCreate(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    discount_amount: float = 0.0
    tax_rate: float = 0.0
    notes: Optional[str] = None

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

class OrderResponse(BaseModel):
    order_number: str
    status: str
    total_amount: float
    created_at: Any  # will be datetime

class ErrorResponse(BaseModel):
    detail: str
