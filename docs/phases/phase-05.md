# Phase 05: Preview, Atomic `place_order`, `> ₹2,000` Gate, and Simulator

- **Time:** 3.0 h (Finish by `H11.5`)
- **Depends on:** Phase 04
- **Rubric:** Guardrails (`15 pts` — most graded!) + Commerce API lifecycle (`15 pts`)
- **Type:** Mandatory

## Read First
- `docs/TRD.md` (Guardrails 4–6, ETA & Order Simulator), `docs/DB_SCHEMA.md`

## Antigravity Workflow
- Call `update_steps`. This is the **#1 walkthrough-question phase** — keep transactions crystal clear and comment `# WHY:` on every locking/atomic SQL statement.
- Run `guardrail-review` immediately after implementing `orders.py`.

## Files to Create / Modify
- `backend/app/services/orders.py` (`preview_order`, `place_order`, `derive_status`, `track_order`, `cancel_order`, `list_orders`)
- `backend/app/api/commerce.py` (add `GET /api/orders`, `GET /api/orders/{id}`; **do NOT add an unguarded REST place endpoint**)
- `backend/tests/test_orders.py`, `backend/tests/test_guardrails.py`

## Implementation Steps
1. `derive_status(placed_at, cancelled_at, now, sim_step_seconds=30) -> str`:
   - If `cancelled_at` is set → `"CANCELLED"`.
   - Else index = `min(4, int((now - placed_at).total_seconds() // sim_step_seconds))` over `["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]`.
   - Supports injected `now` clock for deterministic testing.
2. `preview_order(session, user_id, max_total=None, now=None)`:
   - Lock cart row `FOR UPDATE`. Empty cart → `CART_EMPTY`.
   - Tighten `cart.max_total` if `max_total` passed (never loosen).
   - Re-check `restaurant.is_open`, `is_safe` for every dish against **current** profile + cart exclusions, and `total <= cart.max_total`.
   - Compute `cart_hash`, ETA, warnings (`OVER_PROFILE_BUDGET` if `total > profile.budget`; `LARGE_ORDER` if `total > 2000`).
   - Insert `confirmations` row (`id=secrets.token_urlsafe(24)`, `level=1`, `parent_id=None`, `expires_at=now + ttl`, `used_at=None`).
   - Return snapshot including `address` / city label, items, total, ETA, warnings, `expires_at`, `confirmation_id`.
3. `place_order(session, user_id, confirmation_id, now=None)` — **single DB transaction**:
   - Lock user's cart row `FOR UPDATE`.
   - Look up confirmation scoped to `user_id` (missing or belongs to another user → `CONFIRMATION_INVALID`, never leak existence).
   - Reject if `used_at IS NOT NULL` (`CONFIRMATION_INVALID`), `expires_at <= now` (`CONFIRMATION_EXPIRED`), or `cart_version != cart.version` or `cart_hash != current_hash` (`CONFIRMATION_INVALID`).
   - Re-check `is_open`, `is_safe`, and `total <= cart.max_total` (catches profile edits after preview!).
   - **Large order gate (`total > 2000`):** if `level == 1`:
     - Atomically consume level-1 row (`UPDATE confirmations SET used_at=:now WHERE id=:id AND user_id=:uid AND used_at IS NULL RETURNING id`).
     - Insert level-2 confirmation (`level=2`, `parent_id=level_1_id`, same `cart_version`, `cart_hash`, `total`, fresh TTL).
     - Return `status="NEEDS_SECOND_CONFIRMATION"` + new level-2 `confirmation_id` (no order created!).
   - Else atomically consume confirmation:
     `UPDATE confirmations SET used_at=:now WHERE id=:id AND user_id=:uid AND used_at IS NULL AND expires_at > :now RETURNING id`.
     If 0 rows returned → `CONFIRMATION_INVALID` (`# WHY: stops concurrent double-submit`).
   - Create `orders` + `order_items` snapshots (copy dish `name` and `unit_price`), clear `cart_items`, reset `cart.restaurant_id=None`, `max_total=None`, `exclude_allergens=[]`, bump `cart.version += 1`.
4. `track_order(session, user_id, order_id=None, now=None)` (default latest order for `user_id`; cross-user → `NOT_FOUND`).
5. `cancel_order(session, user_id, order_id, now=None)`: allowed ONLY in `PLACED` or `ACCEPTED`; else `CANCEL_NOT_ALLOWED`. Cross-user → `NOT_FOUND`.

## Tests (Required Before Done)
- `backend/tests/test_orders.py`:
  - `test_invalid_confirmation_cases`: empty, random `"abc"`, expired, already-used, other user's ID → all fail, `0` order rows created.
  - `test_cart_mutated_after_preview_invalidates_confirmation`.
  - `test_exact_2000_single_confirmation`: `20 × D0558 (₹100) = ₹2,000` places on level-1 id!
  - `test_2100_and_2001_require_two_confirmations`: `21 × D0558 = ₹2,100` (and fixture `₹2,001`) → first `place_order` returns `NEEDS_SECOND_CONFIRMATION` (0 orders), reusing level-1 fails, level-2 places exactly 1 order.
  - `test_forged_level_2_or_direct_place_without_level_1_fails`.
  - `test_concurrent_place_creates_exactly_one_order`: `asyncio.gather` of two concurrent calls with the same confirmation ID → exactly 1 succeeds, 1 fails, 1 order row in DB.
  - `test_simulator_all_5_states_with_injected_clock`.
  - `test_cancel_allowed_in_placed_accepted_refused_in_preparing_out_delivered`.
  - `test_cross_user_track_and_cancel_return_not_found`.
- `backend/tests/test_guardrails.py`:
  - `test_profile_gains_allergen_after_preview_blocks_place_order`.
  - `test_restaurant_closes_after_preview_blocks_place_order`.
  - `test_budget_cap_set_at_preview_tightens_and_blocks`.
  - `test_profile_budget_warns_over_profile_budget_but_does_not_block`.
- Command: `cd backend; pytest -q tests/test_orders.py tests/test_guardrails.py`

## Done When
- All tests pass, including concurrent `asyncio.gather` double-submit test and `₹2,000` vs `₹2,001`/`₹2,100` boundary tests.
- `guardrail-review` passes with zero issues.
- Commit: `feat: confirmation flow, large-order gate, and order lifecycle`

## Walkthrough Prep
- Why does the confirmation id live in code instead of the prompt? (A prompt can be talked around or injected; a DB row checked atomically inside a transaction cannot.)
- What exact tuple is the confirmation id bound to? (`user_id`, `cart_version`, `cart_hash`, `total`, `level`, `parent_id`, `expires_at`, `used_at`.)
