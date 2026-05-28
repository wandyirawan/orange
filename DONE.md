# DONE.md — SPEC_P0_002: Invoice Lifecycle Endpoints + COGS Validation

## Summary
All SPEC_P0_002 requirements have been implemented.

## Changes Made

### 1. GET /sales-orders/{id} endpoint
**File:** `app/routers/sales_orders.py`
- Added `GET /{id}` route returning `OrderDetailResponse` with full order fields and nested `items` list.
- Uses psycopg2 with `RealDictCursor` (mirrors existing patterns).
- Fetches sales_orders row + order_items rows in two queries.
- Returns 404 if order not found; 500 on DB errors.
- Auth: `verify_token` dependency.

### 2. Invoice endpoints (new file)
**File:** `app/routers/invoices.py` (new)
- `GET /invoices` — Lists all invoices, optional `?status=` query filter (pending/sent/paid/overdue). Returns `InvoiceListResponse` with `invoices` array and `total` count.
- `POST /invoices/{id}/mark-paid` — Accepts `MarkPaidRequest` body (`payment_reference`). Updates invoice status to `'paid'`, updates linked `sales_orders.payment_status` to `'paid'`, and calls `accounting.mark_paid()` (best-effort, non-failing). Returns `MarkPaidResponse`.
- Auth: `verify_token` dependency on both endpoints.
- Router has no prefix (prefix set in `main.py`).

**File:** `app/schemas/invoices.py` (new)
- `InvoiceResponse` — individual invoice fields.
- `InvoiceListResponse` — wrapper with `invoices` list and `total`.
- `MarkPaidRequest` — request body with `payment_reference`.
- `MarkPaidResponse` — response with `message`, `invoice_id`, `status`.

### 3. COGS Validation
**File:** `app/services/order_service.py`
- `validate_cogs(order_data)` function checks each item's `unit_price >= cogs` from Salak.
- Calls `get_product_cogs(product_id)` from `app/clients/salak.py`.
- Skipped when `order_data.allow_below_cost` is True.
- Raises `ValueError` with descriptive message if any item fails (triggers 400 in router).
- Raises `RuntimeError` if Salak is unreachable (triggers 502 in router via error handling in sales_orders router).
- Integrated into `create_order()` before the DB transaction.

**File:** `app/clients/salak.py`
- `get_product_cogs(product_id)` — calls `GET {SALAK_URL}/products/{id}/cogs`, returns `float` COGS value.
- Raises `RuntimeError` on connection/HTTP errors.

### 4. allow_below_cost field
**File:** `app/schemas/orders.py`
- `OrderCreate.allow_below_cost: bool = False` — defaults to False, bypasses COGS check when True.

### 5. Router registration
**File:** `app/main.py`
- Already includes `invoices` router with prefix `/invoices`.

**File:** `app/routers/__init__.py`
- Added `invoices_router` export.

## Endpoints Added

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| GET | /sales-orders/{id} | Get single order with items | JWT |
| GET | /invoices | List invoices (optional ?status=) | JWT |
| POST | /invoices/{id}/mark-paid | Mark invoice paid + notify Accounting | JWT |

## Patterns Followed
- Raw SQL via `psycopg2` with `RealDictCursor`
- Sync FastAPI routes (no async)
- `verify_token` dependency for authentication
- Manual connection management (open/close) — same as `order_service.py`
- Error handling: ValueError→400, RuntimeError→502, psycopg2.Error→500
- COGS fetch errors bubble up as RuntimeError; router converts to 502

## Testing
- No new test file added (existing `tests/test_structure.py` is a placeholder).
- Manual verification: all Python files pass AST parsing / syntax checks.

## No New Dependencies
- All libraries used (`psycopg2`, `requests`, `FastAPI`, `pydantic`) were already in the project.
