from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
import psycopg2
from psycopg2.extras import RealDictCursor
import logging
from ..config import settings
from ..schemas.orders import OrderCreate, OrderResponse, OrderDetailResponse, OrderItemCreate
from ..schemas.common import ErrorResponse
from ..services.order_service import create_order
from ..auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("", response_model=OrderResponse, responses={400: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def create_sales_order(order_data: OrderCreate, user: dict = Depends(verify_token)):
    """
    Create sales order from any channel (Kelapa, POS, B2B).
    - Applies active promos (overrides price, atomically reserves promo stock)
    - Validates COGS (unless allow_below_cost=true)
    - Inserts DB (sales_orders + order_items)
    - Reserves stock via Salak
    - Generates invoice
    - Sends to Accounting
    Returns OrderResponse with order_number, status, total_amount, created_at.
    """
    try:
        return create_order(order_data, user)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        # Promo stock exhaustion → 409
        if "Promo stock exhausted" in str(e):
            raise HTTPException(status_code=409, detail=str(e))
        # COGS fetch or validation errors → 502
        if "Failed to validate COGS" in str(e) or "Failed to fetch COGS" in str(e):
            raise HTTPException(status_code=502, detail=str(e))
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.exception("Failed to create sales order")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{id}", response_model=OrderDetailResponse, responses={404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def get_sales_order(id: int, user: dict = Depends(verify_token)):
    """
    Get a single sales order by ID with all its items.
    Returns OrderDetailResponse with full order and order_items.
    """
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            # Fetch order
            cur.execute("""
                SELECT id, order_number, channel, customer_id, customer_name,
                       customer_email, customer_phone, billing_address, shipping_address,
                       subtotal, tax_amount, total_amount, currency, status,
                       payment_status, payment_method, payment_reference, notes,
                       created_at, updated_at
                FROM sales_orders
                WHERE id = %s
            """, (id,))
            order = cur.fetchone()
            if not order:
                raise HTTPException(status_code=404, detail=f"Order {id} not found")
            
            # Fetch items
            cur.execute("""
                SELECT product_id, product_name, quantity, unit_price,
                       discount_amount, tax_rate, notes
                FROM order_items
                WHERE sales_order_id = %s
                ORDER BY id
            """, (id,))
            items_rows = cur.fetchall()
            items = [
                OrderItemCreate(
                    product_id=row['product_id'],
                    product_name=row['product_name'],
                    quantity=row['quantity'],
                    unit_price=float(row['unit_price']),
                    discount_amount=float(row['discount_amount']),
                    tax_rate=float(row['tax_rate']),
                    notes=row['notes']
                )
                for row in items_rows
            ]
            
            return OrderDetailResponse(
                id=order['id'],
                order_number=order['order_number'],
                channel=order['channel'],
                customer_id=order['customer_id'],
                customer_name=order['customer_name'],
                customer_email=order['customer_email'],
                customer_phone=order['customer_phone'],
                billing_address=order['billing_address'],
                shipping_address=order['shipping_address'],
                subtotal=float(order['subtotal']),
                tax_amount=float(order['tax_amount']),
                total_amount=float(order['total_amount']),
                currency=order['currency'],
                status=order['status'],
                payment_status=order['payment_status'],
                payment_method=order['payment_method'],
                payment_reference=order['payment_reference'],
                notes=order['notes'],
                created_at=str(order['created_at']),
                updated_at=str(order['updated_at']),
                items=items
            )
    except HTTPException:
        raise
    except psycopg2.Error as e:
        logger.exception("Database error fetching order")
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to fetch sales order")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()
