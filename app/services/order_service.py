import logging
import psycopg2
from ..config import settings
from ..utils import generate_order_number, generate_invoice_number, generate_delivery_number
from ..schemas.orders import OrderCreate, OrderItemCreate, OrderResponse
from ..clients.salak import reserve_stock, get_product_cogs
from ..clients.accounting import send_invoice

logger = logging.getLogger(__name__)

def validate_cogs(order_data: OrderCreate) -> None:
    """
    Validate that each item's unit_price >= COGS from Salak.
    Skipped if allow_below_cost is True.
    Raises ValueError if any item fails validation.
    """
    if order_data.allow_below_cost:
        logger.info("COGS validation bypassed: allow_below_cost=True")
        return
    
    for item in order_data.items:
        try:
            cogs = get_product_cogs(item.product_id)
            if item.unit_price < cogs:
                raise ValueError(
                    f"Item {item.product_id} unit_price {item.unit_price} is below "
                    f"COGS {cogs}. Use allow_below_cost=true to override."
                )
            logger.debug(f"COGS validation passed for product {item.product_id}: "
                        f"unit_price={item.unit_price} >= cogs={cogs}")
        except Exception as e:
            if isinstance(e, ValueError):
                raise
            # Treat other errors (network, etc.) as 502 service unavailable
            logger.error(f"COGS fetch failed for product {item.product_id}: {e}")
            raise RuntimeError(f"Failed to validate COGS: {e}")

def create_order(order_data: OrderCreate, user: dict) -> OrderResponse:
    """
    Core business logic for creating a sales order:
    0. Validate COGS (if not allow_below_cost)
    1. Insert sales_orders
    2. Insert order_items
    3. Reserve stock via Salak
    4. Generate invoice (placeholder)
    Returns OrderResponse.
    """
    # Validate COGS before proceeding
    validate_cogs(order_data)
    
    conn = psycopg2.connect(settings.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            # Insert sales order
            order_number = generate_order_number()
            cur.execute("""
                INSERT INTO sales_orders (
                    order_number, channel, customer_id, customer_name,
                    customer_email, customer_phone, billing_address,
                    shipping_address, subtotal, tax_amount, total_amount,
                    currency, payment_method, payment_reference, notes, status
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id, order_number, created_at
            """, (
                order_number,
                order_data.channel,
                order_data.customer_id,
                order_data.customer_name,
                order_data.customer_email,
                order_data.customer_phone,
                order_data.billing_address,
                order_data.shipping_address,
                order_data.subtotal,
                order_data.tax_amount,
                order_data.total_amount,
                order_data.currency,
                order_data.payment_method,
                order_data.payment_reference,
                order_data.notes,
                "confirmed",  # assume payment already confirmed by channel
            ))
            row = cur.fetchone()
            sales_order_id = row[0]
            # Insert items
            for item in order_data.items:
                cur.execute("""
                    INSERT INTO order_items (
                        sales_order_id, product_id, product_name,
                        quantity, unit_price, discount_amount,
                        tax_rate, line_total, notes
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, (
                    sales_order_id,
                    item.product_id,
                    item.product_name,
                    item.quantity,
                    item.unit_price,
                    item.discount_amount,
                    item.tax_rate,
                    item.line_total,
                    item.notes,
                ))
            conn.commit()
        # Reserve stock via Salak (async? for now synchronous)
        try:
            reserve_payload = [
                {"product_id": item.product_id, "quantity": item.quantity}
                for item in order_data.items
            ]
            reservation_id = reserve_stock(reserve_payload)
            # Update reservation_id in DB
            with psycopg2.connect(settings.DATABASE_URL) as conn2:
                with conn2.cursor() as cur2:
                    cur2.execute(
                        "UPDATE sales_orders SET reservation_id = %s WHERE id = %s",
                        (reservation_id, sales_order_id)
                    )
                    conn2.commit()
        except Exception as e:
            logger.error(f"Stock reservation failed: {e}")
        # Generate invoice
        invoice_number = generate_invoice_number()
        with psycopg2.connect(settings.DATABASE_URL) as conn3:
            with conn3.cursor() as cur3:
                cur3.execute("""
                    INSERT INTO invoices (invoice_number, sales_order_id, amount, tax_amount, due_date, status)
                    VALUES (%s, %s, %s, %s, NOW() + INTERVAL '30 days', 'pending')
                """, (invoice_number, sales_order_id, order_data.total_amount, order_data.tax_amount))
                conn3.commit()
        # Send to Accounting service
        try:
            send_invoice(invoice_id=sales_order_id, amount=float(order_data.total_amount))
        except Exception as e:
            logger.error(f"Failed to send invoice to Accounting: {e}")
        return OrderResponse(
            order_number=order_number,
            status="confirmed",
            total_amount=order_data.total_amount,
            created_at=str(row[2]),
        )
    except psycopg2.Error as e:
        conn.rollback()
        raise RuntimeError(f"Database error: {e}")
    finally:
        conn.close()
