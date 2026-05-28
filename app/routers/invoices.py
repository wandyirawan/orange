from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
import psycopg2
from psycopg2.extras import RealDictCursor
import logging
from ..config import settings
from ..schemas.invoices import InvoiceResponse, InvoiceListResponse, MarkPaidRequest, MarkPaidResponse
from ..schemas.common import ErrorResponse
from ..clients.accounting import mark_paid as accounting_mark_paid
from ..auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("", response_model=InvoiceListResponse, responses={500: {"model": ErrorResponse}})
def get_invoices(status: Optional[str] = Query(None), user: dict = Depends(verify_token)):
    """
    Get all invoices, optionally filtered by status.
    status query param: pending, sent, paid, overdue (optional)
    Returns InvoiceListResponse with list of invoices.
    """
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            if status:
                cur.execute("""
                    SELECT id, invoice_number, sales_order_id, amount, tax_amount,
                           due_date, status, payment_reference, created_at
                    FROM invoices
                    WHERE status = %s
                    ORDER BY created_at DESC
                """, (status,))
            else:
                cur.execute("""
                    SELECT id, invoice_number, sales_order_id, amount, tax_amount,
                           due_date, status, payment_reference, created_at
                    FROM invoices
                    ORDER BY created_at DESC
                """)
            
            rows = cur.fetchall()
            invoices = [
                InvoiceResponse(
                    id=row['id'],
                    invoice_number=row['invoice_number'],
                    sales_order_id=row['sales_order_id'],
                    amount=float(row['amount']),
                    tax_amount=float(row['tax_amount']),
                    due_date=str(row['due_date']) if row['due_date'] else None,
                    status=row['status'],
                    payment_reference=row['payment_reference'],
                    created_at=str(row['created_at'])
                )
                for row in rows
            ]
            
            return InvoiceListResponse(invoices=invoices, total=len(invoices))
    except psycopg2.Error as e:
        logger.exception("Database error fetching invoices")
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to fetch invoices")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()

@router.post("/{id}/mark-paid", response_model=MarkPaidResponse, responses={404: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
def mark_invoice_as_paid(id: int, request: MarkPaidRequest, user: dict = Depends(verify_token)):
    """
    Mark an invoice as paid.
    - Updates invoice status to 'paid' in database
    - Calls accounting service mark_paid
    - Updates sales_orders payment_status to 'paid'
    """
    conn = None
    try:
        conn = psycopg2.connect(settings.DATABASE_URL, cursor_factory=RealDictCursor)
        with conn.cursor() as cur:
            # Fetch invoice
            cur.execute("""
                SELECT id, invoice_number, sales_order_id, status, amount
                FROM invoices
                WHERE id = %s
            """, (id,))
            invoice = cur.fetchone()
            if not invoice:
                raise HTTPException(status_code=404, detail=f"Invoice {id} not found")
            
            # Update invoice status to paid
            cur.execute("""
                UPDATE invoices
                SET status = 'paid', payment_reference = %s
                WHERE id = %s
            """, (request.payment_reference, id))
            
            # Update sales_orders payment_status to paid
            cur.execute("""
                UPDATE sales_orders
                SET payment_status = 'paid'
                WHERE id = %s
            """, (invoice['sales_order_id'],))
            
            conn.commit()
            
            # Call accounting service
            try:
                accounting_mark_paid(id, request.payment_reference)
                logger.info(f"Invoice {id} marked as paid and notified Accounting")
            except Exception as e:
                logger.error(f"Failed to notify Accounting for invoice {id}: {e}")
                # Don't fail if accounting notification fails; invoice is already marked paid locally
        
        return MarkPaidResponse(
            message=f"Invoice {id} marked as paid",
            invoice_id=id,
            status="paid"
        )
    except HTTPException:
        raise
    except psycopg2.Error as e:
        logger.exception("Database error updating invoice")
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        logger.exception("Failed to mark invoice as paid")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn:
            conn.close()
