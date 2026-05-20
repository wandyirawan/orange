from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from ..config import settings
from ..schemas.orders import OrderCreate, OrderResponse
from ..schemas.common import ErrorResponse
from ..services.order_service import create_order
from ..auth import verify_token
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/sales-orders", response_model=OrderResponse, responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def create_sales_order(order_data: OrderCreate, user: dict = Depends(verify_token)):
    """
    Create sales order from any channel (Kelapa, POS, B2B).
    - Validates order
    - Inserts DB (sales_orders + order_items)
    - Reserves stock via Salak
    - Generates invoice
    - Sends to Accounting
    Returns OrderResponse with order_number, status, total_amount, created_at.
    """
    try:
        return create_order(order_data, user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Failed to create sales order")
        raise HTTPException(status_code=500, detail=str(e))

# TODO: Add get_sales_order endpoint
