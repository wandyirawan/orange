# DONE.md — SPEC_P1_001: Promo & Flash Sale

## Summary
Implemented promo/flash sale functionality for Orange: a time-bound price override with limited stock. When a customer places an order during an active promo period, the promo price is used instead of the regular selling price.

## Files Created

### `migrations/003_add_promos.sql`
- Creates `promos` table with columns: id, name, product_id, promo_price, start_date, end_date, max_qty, used_qty, is_active, created_at, updated_at
- Creates index `idx_promos_product_active` for fast lookup of active promos by product_id

### `app/schemas/promos.py`
- `PromoCreate` — input schema with validators for positive price and end_after_start
- `PromoUpdate` — partial update schema (all fields optional)
- `PromoResponse` — full promo response
- `PromoListResponse` — list wrapper with total count
- `PromoDisableResponse` — disable confirmation response

### `app/routers/promos.py`
- `POST /promos` — Create promo with COGS validation (rejects 400 if promo_price < COGS)
- `GET /promos` — List all promos, newest first
- `GET /promos/active` — List currently active promos (NOW() between start/end, used_qty < max_qty, is_active=true)
- `PUT /promos/{id}` — Partial update with COGS re-validation if promo_price changes
- `POST /promos/{id}/disable` — Set is_active=false
- All endpoints require JWT auth via `verify_token`

## Files Modified

### `app/main.py`
- Imported `promos` router
- Registered router at `/promos` prefix with `promos` tag

### `app/schemas/orders.py`
- Added `promo_id: Optional[int] = None` to `OrderItemCreate`

### `app/services/order_service.py`
- Added `apply_promos(order_data)` function:
  - Iterates order items, looks up active promos via `SELECT ... FOR UPDATE`
  - Validates promo_price >= COGS at order time
  - Atomically increments `used_qty` via `UPDATE ... WHERE used_qty < max_qty AND is_active=true RETURNING used_qty`
  - If no row returned → stock exhausted → raises RuntimeError
  - Overrides `item.unit_price` with promo_price, sets `item.promo_id`
- Modified `validate_cogs(order_data)`:
  - Items with promo applied (`promo_id is not None`) always validate COGS regardless of `allow_below_cost`
  - Non-promo items retain original `allow_below_cost` behavior
- Modified `create_order()`:
  - Calls `apply_promos()` before COGS validation
  - Calls `validate_cogs()` after promos applied

### `app/routers/sales_orders.py`
- Added 409 response for promo stock exhaustion (`"Promo stock exhausted"` detection)
- Updated docstring to mention promo application step

## Rules Compliance
1. **promo_price >= COGS**: Validated on creation (POST /promos) and at order time (in apply_promos)
2. **Limited stock**: Atomic `UPDATE ... WHERE used_qty < max_qty RETURNING used_qty` — checks row returned
3. **Time-bound**: Queries check `NOW() >= start_date AND NOW() <= end_date`
4. **No stacking**: Promos override unit_price; no coupon integration added
5. **Active + stock check**: Both conditions required for promo application

## Verification Steps
1. Run migrations: `python migrate.py` (or app startup auto-runs)
2. Start Orange: `python -m granian --port 8001 app.main:app`
3. Create a promo: `POST /promos` with valid data, verify 400 if promo_price < COGS
4. List promos: `GET /promos` and `GET /promos/active`
5. Update promo: `PUT /promos/{id}`
6. Disable promo: `POST /promos/{id}/disable`
7. Create order with product that has active promo → verify promo_price used
8. Create order when promo stock exhausted → verify 409 response
9. Verify edge case: concurrent orders don't exceed max_qty (atomic increment)
