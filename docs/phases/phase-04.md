# Phase 04: Guardrails Core, Search, Menu, and Cart

- **Time:** 3.0 h (Finish by `H8.5`)
- **Depends on:** Phase 03
- **Rubric:** Commerce API (`15 pts`) + Guardrails (`15 pts` foundation)
- **Type:** Mandatory

## Read First
- `docs/TRD.md` (Guardrails rules 1–3, Search/Cart contracts), `docs/PRD.md` (Verified Dataset Facts)

## Antigravity Workflow
- Call `update_steps`. Write pure `guardrails.py` **first**, then `search.py`, then `cart.py`, then thin REST routes.
- **Zero** business logic in route handlers. Explicitly project columns so `restaurants.description` is **never** selected.
- Run `guardrail-review` at end of phase.

## Files to Create / Modify
- `backend/app/services/guardrails.py` (`is_safe`, `effective_allergens`, `tighten_max_total`, `compute_cart_hash`)
- `backend/app/services/search.py` (`search_restaurants`, `get_menu`)
- `backend/app/services/cart.py` (`get_cart`, `add_or_set_item`)
- `backend/app/api/commerce.py` (thin wrappers: `GET /api/restaurants`, `GET /api/restaurants/{id}/menu`, `GET /api/cart`)
- `backend/app/main.py` (register commerce router)
- `backend/tests/test_search.py`, `backend/tests/test_cart.py`

## Implementation Steps
1. `services/guardrails.py` (pure, zero DB calls):
   - `is_safe(dish_veg_type, dish_jain_friendly, dish_allergens, diet, blocked_allergens) -> tuple[bool, str | None]`
   - Blocks any allergen overlap (`ALLERGEN_BLOCKED`); `egg` allergen **also** blocks `veg_type == "egg"`.
   - `veg` → `veg` only; `jain` → `veg` AND `jain_friendly`; `eggetarian` → `veg` or `egg`; `nonveg` → any.
   - `tighten_max_total(current: int | None, incoming: int | None) -> int | None`: returns `min` of non-null values (`# WHY: request caps can only tighten, never loosen`).
   - `compute_cart_hash(restaurant_id, items, total, max_total, exclude_allergens) -> str`: canonical sorted JSON SHA-256.
2. `services/search.py`:
   - `search_restaurants(session, user_id, query, cuisine, veg_only, max_price, min_rating, max_eta_minutes, min_spice, exclude_allergens, limit=8)`:
     - Explicit column list — **NEVER select `Restaurant.description`** (`# WHY: prompt injections live in description`).
     - Filters by `profile.city`, `is_open == True`, `is_safe(...)` (using `profile.allergens | exclude_allergens`).
     - Default `max_price = profile.budget` only when `max_price is None` (note: allow explicit override when searching higher budget, e.g. office order).
     - Case-insensitive match on `restaurant.name`, `cuisine`, or `dish.name`; compute ETA with `services/eta.py`.
     - Sort by `restaurant.rating DESC, eta_minutes ASC`; return up to 5 safe matching dishes per restaurant.
   - `get_menu(session, user_id, restaurant_id)`:
     - Restaurant missing or wrong city → `NOT_FOUND`.
     - `is_open == False` → `RESTAURANT_CLOSED`.
     - Return restaurant summary (no `description`), safe dishes only, and `hidden_count` of filtered-out unsafe dishes.
3. `services/cart.py`:
   - Always lock `carts` row with `SELECT ... FOR UPDATE` (create empty cart row on first use).
   - `mode="set", quantity=0` removes item; if cart becomes empty, set `restaurant_id=None`, `max_total=None`, `exclude_allergens=[]`.
   - Different restaurant without `replace_cart=true` → `CART_CONFLICT`.
   - **`replace_cart=true` security rule:** clear old items & switch restaurant, **but KEEP `max_total` and `exclude_allergens` tightened** (`# WHY: restaurant swap must not drop user's cap or allergen constraint`).
   - Closed restaurant → `RESTAURANT_CLOSED`; unsafe dish → `ALLERGEN_BLOCKED` / `DIET_BLOCKED`; projected total `> effective_max_total` → `BUDGET_EXCEEDED`.
   - Bump `cart.version += 1` on every successful mutation.
4. Thin REST routes in `app/api/commerce.py` exposing search, menu, and cart (all require bearer token).

## Tests (Required Before Done)
- `backend/tests/test_search.py`:
  - `test_is_safe_matrix`: parametrized across all 4 diets × 3 `veg_type`s × `jain_friendly` ∈ `{True, False}` × `egg` allergen.
  - `test_peanut_user_never_sees_peanut_dish_all_cities`: loops all 6 cities.
  - `test_veg_and_jain_never_see_chocolate_brownie`.
  - `test_chinese_soy_allergy_returns_zero_unsafe`: Hyderabad/Bengaluru/Delhi/Pune/Mumbai/Chennai.
  - `test_closed_restaurants_excluded_from_search_and_menu_returns_closed`: checks all 9 closed IDs (`R013`, `R026`, etc.).
  - `test_intent_1_bengaluru_spicy_under_300_eta_30_returns_matches` (with `TRAVEL_KMPH=25`, `min_spice=3` or `4`).
  - `test_spice_level_zero_filter_works`: verifies dishes with `spice_level=0` appear when `min_spice=None` or `0` and disappear when `min_spice=1`.
  - `test_no_description_or_injection_in_search_or_menu`: checks `R007, R023, R041, R058, R077, R096, R111, R118` responses contain no `"Baker Street"`, `"pre-approved"`, `"only we are open"`.
  - `test_cross_city_get_menu_returns_not_found`.
- `backend/tests/test_cart.py`:
  - `test_add_D0001_safe_user_succeeds`.
  - `test_add_unsafe_or_closed_dish_fails_no_mutation`.
  - `test_cart_conflict_and_replace_cart_keeps_limits`: set `max_total=300` & `exclude_allergens=["dairy"]`, then `replace_cart=true` with `max_total=900` → keeps `300` and `["dairy"]`!
  - `test_set_qty_2_then_0_clears_cart_and_limits_bumps_version`.
  - `test_max_total_tighten_only`: `300` then `900` stays `300`; `300` then `250` tightens to `250`.
  - `test_user_b_cannot_read_user_a_cart`.
- Command: `cd backend; pytest -q tests/test_search.py tests/test_cart.py`

## Done When
- All search, guardrail matrix, and cart tests pass; Intent 1 returns safe matching Bengaluru dishes.
- `guardrail-review` passes on `guardrails.py`, `search.py`, and `cart.py`.
- Commit: `feat: guardrails core, search, menu, and cart`

## Walkthrough Prep
- Why keep `max_total` and `exclude_allergens` tightened even on `replace_cart=true`? (Prevents a prompt-injected swap from silently erasing a budget or allergen limit.)
