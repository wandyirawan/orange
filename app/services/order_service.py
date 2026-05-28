import logging
import psycopg2
from ..config import settings
from ..utils import generate_order_number, generate_invoice_number, generate_delivery_number
from ..schemas.orders import OrderCreate, OrderItemCreate, OrderResponse
from ..clients.salak import reserve_stock, get_product_cogs
from ..clients.accounting import send_invoice

logger = logging.getLogger(__name__)

def apply_promos(order_data: OrderCreate) -> None:
    """
    For each item, check for an active promo. If found, atomically increment
    used_qty and override the item's unit_price with the promo_price.
    Raises RuntimeError if promo stock is exhausted (409).
    """
    conn = psycopg2.connect(settings.DATABASE_URL)
    try:
        with conn.cursor() as cur:
            for item in order_data.items:
                # Find active promo for this product_id
                cur.execute("""
                    SELECT id, promo_price
                    FROM promos
                    WHERE product_id = %s
                      AND is_active = true
                      AND NOW() >= start_date
                      AND NOW() <= end_date
                      AND used_qty < max_qty
                    ORDER BY id ASC
                    LIMIT 1
                    FOR UPDATE
                """, (item.product_id,))
                promo = cur.fetchone()
                if not promo:
                    continue  # no active promo, use payload price

                promo_id = promo[0]
                promo_price = float(promo[1])

                # Validate promo_price >= COGS at order time
                try:
                    cogs = get_product_cogs(item.product_id)
                    if promo_price < cogs:
                        raise RuntimeError(
                            f"Promo {promo_id} price {promo_price} is below COGS {cogs} "
                            f"for product {item.product_id}"
                        )
                except RuntimeError:
                    raise
                except Exception as e:
                    logger.error(f"COGS fetch failed for product {item.product_id}: {e}")
                    raise RuntimeError(f"Failed to validate COGS for promo: {e}")

                # Atomically increment used_qty
                cur.execute("""
                    UPDATE promos
                    SET used_qty = used_qty + 1
                    WHERE id = %s
                      AND used_qty < max_qty
                      AND is_active = true
                    RETURNING used_qty
                """, (promo_id,))
                result = cur.fetchone()
                if not result:
                    raise RuntimeError(
                        f"Promo stock exhausted for product {item.product_id} "
                        f"(promo {promo_id})"
                    )

                # Override item price with promo price
                item.unit_price = promo_price
                item.promo_id = promo_id
                logger.info(
                    f"Applied promo {promo_id} to product {item.product_id}: "
                    f"price={promo_price}, used_qty={result[0]}"
                )

        conn.commit()
    except RuntimeError:
        conn.rollback()
        raise
    except psycopg2.Error as e:
        conn.rollback()
        logger.exception("Database error applying promos")
        raise RuntimeError(f"Database error applying promos: {e}")
    finally:
        conn.close()


def validate_cogs(order_data: OrderCreate, user: dict) -> None:
    """
    Validate that each item's unit_price >= COGS from Salak.
    Skipped if allow_below_cost is True AND the item has no promo applied.
    Items with promo applied are always validated against COGS.
    Raises ValueError if any item fails validation.
    Raises PermissionError if allow_below_cost is True but user is not admin.
    """
    for item in order_data.items:
        # Items with promo applied: always validate COGS
        if item.promo_id is not None:
            try:
                cogs = get_product_cogs(item.product_id)
                if item.unit_price < cogs:
                    raise ValueError(
                        f"Item {item.product_id} promo_price {item.unit_price} is below "
                        f"COGS {cogs}. Promo prices must be >= COGS."
                    )
            except ValueError:
                raise
            except Exception as e:
                logger.error(f"COGS fetch failed for product {item.product_id}: {e}")
                raise RuntimeError(f"Failed to validate COGS: {e}")
            continue

        # Non-promo items: respect allow_below_cost (admin-only)
        if order_data.allow_below_cost:
            if user.get("role") != "admin":
                raise PermissionError("Only admins can override COGS validation")
            continue

        try:
            cogs = get_product_cogs(item.product_id)
            if item.unit_price < cogs:
                raise ValueError(
                    f"Item {item.product_id} unit_price {item.unit_price} is below "
                    f"COGS {cogs}. Use allow_below_cost=true to override."
                )
            logger.debug(f"COGS validation passed for product {item.product_id}: "
                        f"unit_price={item.unit_price} >= cogs={cogs}")
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"COGS fetch failed for product {item.product_id}: {e}")
            raise RuntimeError(f"Failed to validate COGS: {e}")


def create_order(order_data: OrderCreate, user: dict) -> OrderResponse:
    """
    Core business logic for creating a sales order:
    0. Apply active promos (atomically reserve promo stock)
    1. Validate COGS (if not allow_below_cost)
    2. Insert sales_orders
    3. Insert order_items
    4. Reserve stock via Salak
    5. Generate invoice (placeholder)
    Returns OrderResponse.
    """
    # Apply promos before COGS validation (overrides unit_price, reserves stock)
    try:
        apply_promos(order_data)
    except RuntimeError as e:
        raise

    # Validate COGS after promos applied
    validate_cogs(order_data, user)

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
