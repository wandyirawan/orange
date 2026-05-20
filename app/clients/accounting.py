import requests
from ..config import settings

def send_invoice(invoice_id: int, amount: float, due_date: str = None):
    """
    Send invoice to Accounting service.
    IDEMPOTENT: use invoice_id as idempotency key.
    """
    url = f"{settings.ACCOUNTING_URL}/invoices"
    payload = {
        "invoice_id": invoice_id,
        "amount": amount,
        "due_date": due_date,
    }
    resp = requests.post(url, json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()

def mark_paid(invoice_id: int, payment_reference: str):
    """
    Mark invoice as paid in Accounting.
    """
    url = f"{settings.ACCOUNTING_URL}/invoices/{invoice_id}/mark-paid"
    payload = {"payment_reference": payment_reference}
    resp = requests.post(url, json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()
