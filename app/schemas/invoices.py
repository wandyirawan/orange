from pydantic import BaseModel
from typing import Optional, Any

class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    sales_order_id: int
    amount: float
    tax_amount: float
    due_date: Optional[str]
    status: str
    payment_reference: Optional[str]
    created_at: Any

class InvoiceListResponse(BaseModel):
    invoices: list[InvoiceResponse]
    total: int

class MarkPaidRequest(BaseModel):
    payment_reference: str

class MarkPaidResponse(BaseModel):
    message: str
    invoice_id: int
    status: str
