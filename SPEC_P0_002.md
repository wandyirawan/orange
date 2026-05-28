# SPEC_P0_002: Invoice Lifecycle Endpoints + COGS Validation for Orange

## Description
Add missing endpoints to complete the sales order & invoice lifecycle:
1. GET sales order by ID
2. GET all invoices
3. POST mark invoice as paid (with router endpoint)
4. COGS validation: before creating order, check unit_price >= cost_price from Salak API

## Acceptance Criteria
- [ ] `GET /sales-orders/{id}` returns full order with items
- [ ] `GET /invoices` returns invoice list (optional ?status= filter)
- [ ] `POST /invoices/{id}/mark-paid` updates invoice status, notifies Accounting
- [ ] On `POST /sales-orders`, validate each item's `unit_price >= cogs` (fetched from Salak). If below, return 400 with message. Skip validation if channel sends `allow_below_cost: true` in payload.
- [ ] New `allow_below_cost` field in `OrderCreate` schema (default false)
- [ ] No new dependencies
- [ ] All existing code still works

## Files to Modify
- `app/routers/sales_orders.py` — add GET single order endpoint
- `app/routers/` — new file `app/routers/invoices.py` for invoice endpoints
- `app/schemas/orders.py` — add `allow_below_cost: bool = False` to OrderCreate
- `app/services/order_service.py` — add COGS validation call to Salak before order creation
- `app/clients/salak.py` — implement `get_product_cogs(product_id)` using `requests.get`
- `app/main.py` — include new invoices router

## Do
- Mirror existing patterns: raw SQL via psycopg2, sync routes, verify_token
- Invoice router: prefix `/invoices`, tags `["invoices"]`
- COGS validation: call Salak's `GET /products/{id}/cogs` per item, compare. If any item fails, reject entire order with 400.
- Use `allow_below_cost` flag to bypass COGS check (for clearance, loss leader)
- Mark-paid: update invoice status to 'paid', call `mark_paid()` in accounting client, update `sales_orders.payment_status` to 'paid'

## Don't
- Do NOT change order creation flow structure
- Do NOT introduce new dependencies
- Do NOT add complex authorization — JWT is enough
- Do NOT implement promo/discount logic (that's P1)
- If Salak is unreachable, fail gracefully with 502

## Context
Salak now exposes `GET /products/{id}/cogs` (SPEC_P0_001).
Accounting (Lime) already has `POST /invoices` and `POST /invoices/{id}/mark-paid`.
Orange's client `app/clients/accounting.py` already has `send_invoice()` and `mark_paid()` functions.
Orange currently has no GET endpoints for orders/invoices after creation.

## Completion
Write DONE.md summarizing all changes made, endpoints added, and test results.
