# DONE.md — SPEC_P1_002: allow_below_cost Admin-Only Authorization

## Summary
Restricted the `allow_below_cost` flag to admin users only. Non-admin users attempting to bypass COGS validation now receive HTTP 403.

## Changes Made

### 1. `app/services/order_service.py`
- **`validate_cogs(order_data, user)`** — Added `user: dict` parameter.
- Before the `allow_below_cost` bypass (line 118-119), added role check:
  ```python
  if user.get("role") != "admin":
      raise PermissionError("Only admins can override COGS validation")
  ```
- Updated `create_order()` to pass `user` to `validate_cogs(order_data, user)`.

### 2. `app/routers/sales_orders.py`
- Added `PermissionError` catch in `create_sales_order` endpoint, returning HTTP 403:
  ```python
  except PermissionError as e:
      raise HTTPException(status_code=403, detail=str(e))
  ```

## Behavior
| Scenario | Role | Result |
|---|---|---|
| `allow_below_cost=true` | admin | COGS bypass allowed (unchanged) |
| `allow_below_cost=true` | user | 403 "Only admins can override COGS validation" |
| `allow_below_cost=false` | any | Normal COGS validation applies (unchanged) |
| Promo items | any | Always COGS-validated regardless of role (unchanged) |

## Files Modified
- `/home/wandy/Sandbox/orange/app/services/order_service.py` — 3 lines added/changed
- `/home/wandy/Sandbox/orange/app/routers/sales_orders.py` — 2 lines added

## Acceptance Criteria
- [x] `allow_below_cost=true` + non-admin → 403
- [x] `allow_below_cost=true` + admin → allowed
- [x] `allow_below_cost=false` → no change
- [x] Promo items still always enforce COGS
- [x] Minimal change — no new deps, no tables, no promo behavior changes
