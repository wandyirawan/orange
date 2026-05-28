# SPEC_P1_002: allow_below_cost — Admin-Only Authorization

## Description
Restrict the `allow_below_cost` flag so only users with `role: "admin"` can bypass COGS validation. Mangosteen JWT already includes `role` field (`"admin"` or `"user"`).

## Acceptance Criteria
- [ ] If `allow_below_cost=true` AND JWT `role != "admin"` → return 403 `{"detail": "Only admins can override COGS validation"}`
- [ ] If `allow_below_cost=true` AND JWT `role == "admin"` → allow (existing behavior)
- [ ] If `allow_below_cost=false` → no change (existing COGS validation applies)
- [ ] Promo items still always enforce COGS regardless of role (existing behavior, no change)

## Files to Modify
- `app/services/order_service.py` — add role check in `create_order()` or `validate_cogs()` before the allow_below_cost bypass

## Logic
```python
# In validate_cogs() or create_order(), before the allow_below_cost check:
if order_data.allow_below_cost:
    if user.get("role") != "admin":
        raise PermissionError("Only admins can override COGS validation")
    continue  # skip COGS check for admin
```

Then catch `PermissionError` in `sales_orders.py` router → return 403.

## Do
- Use existing JWT `user` dict (from `verify_token`) — it contains `role`
- Minimal change — just the role check + error handling
- Mirror existing error handling pattern in sales_orders.py

## Don't
- Do NOT change promo behavior
- Do NOT add new tables or dependencies
- Do NOT change existing COGS validation logic for non-admin users

## Context
Mangosteen JWT payload includes: `{"sub": "...", "email": "...", "role": "admin"}`.
Orange's `verify_token()` returns this dict as `user`.
Existing `create_order(order_data, user)` already receives the user dict.

## Completion
Write DONE.md with summary.
