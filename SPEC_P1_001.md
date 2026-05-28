# SPEC_P1_001: Promo & Flash Sale

## Description
Add promo/flash sale functionality to Orange. A promo is a time-bound price override
with limited stock. When a customer places an order during the promo period, the
promo price is used instead of the regular selling price.

## Rules (from CTO)
1. Promo price CANNOT be below COGS — validate on creation and order
2. Flash sale stock is limited — `used_qty` cannot exceed `max_qty`
3. Promo is time-bound — only valid between `start_date` and `end_date`
4. No stacking — future coupons will NOT combine with promos
5. If promo is active AND has remaining stock, use promo_price. Otherwise use base price.

## Acceptance Criteria
- [ ] Migration creates `promos` table in Orange
- [ ] `POST /promos` — create promo (name, product_id, promo_price, start_date, end_date, max_qty)
- [ ] `GET /promos` — list all promos
- [ ] `GET /promos/active` — list currently active promos (now between start/end, used_qty < max_qty)
- [ ] `PUT /promos/{id}` — update promo
- [ ] `POST /promos/{id}/disable` — deactivate promo
- [ ] On `POST /sales-orders`: for each item, check if active promo exists → use promo_price, atomically increment used_qty
- [ ] Validate on promo creation: promo_price >= COGS (fetch from Salak). Reject if below with 400.
- [ ] Edge case: if promo stock runs out mid-order creation, reject with 409
- [ ] All new endpoints require JWT

## Files to Create
- `migrations/003_add_promos.sql` — promos table
- `app/routers/promos.py` — CRUD endpoints
- `app/schemas/promos.py` — Pydantic models

## Files to Modify
- `app/main.py` — include promos router
- `app/services/order_service.py` — check for active promo before pricing, increment used_qty
- `app/schemas/orders.py` — add `promo_id: Optional[int]` to OrderItemCreate and OrderResponse items
- `app/clients/salak.py` — ensure `get_product_cogs()` function exists

## DB Schema
```sql
CREATE TABLE promos (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    product_id INT NOT NULL,
    promo_price NUMERIC(12,2) NOT NULL,
    start_date TIMESTAMP NOT NULL,
    end_date TIMESTAMP NOT NULL,
    max_qty INT NOT NULL DEFAULT 0,
    used_qty INT NOT NULL DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

## Do
- Use existing psycopg2 raw SQL pattern
- Mirror existing router/service/schema patterns from Orange
- Atomic increment: `UPDATE promos SET used_qty = used_qty + 1 WHERE id=%s AND used_qty < max_qty RETURNING used_qty` → check if row returned
- COGS validation on promo create: call `http://localhost:8000/products/{product_id}/cogs`
- Promo lookup in order_service: if active promo for product_id, use that price instead of unit_price from payload

## Don't
- Do NOT allow promo_price < COGS
- Do NOT implement coupon/discount stacking
- Do NOT change order creation flow structure
- Do NOT introduce new dependencies

## Context
Salak now has `GET /products/{id}/cogs`. Orange's client `app/clients/salak.py` has `get_product_cogs()`.
COGS validation on order creation already exists in order_service.py (from P0-2).
allow_below_cost flag exists in OrderCreate schema but promos override pricing separately.

## Completion
Write DONE.md with summary and verification steps.
