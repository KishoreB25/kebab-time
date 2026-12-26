---
name: guardrail-review
description: Use after changing search, cart, preview, place_order, MCP tools or the agent loop, and before any deploy, to check safety and isolation.
---
# Guardrail review
Report each item as pass or fail with file and line. Do not fix until reported.

- Allergen and diet checked at all 5 points: search, menu, add, preview, place.
- Egg allergy blocks `veg_type=egg`; `jain` needs `veg` and `jain_friendly`.
- Confirmation: owner, expiry, cart version and canonical hash, single use under concurrency (`UPDATE ... WHERE used_at IS NULL RETURNING` + DB `UNIQUE`).
- Above Rs 2000 cannot place on a level-1 id; level-2 links to consumed level-1 (`parent_id`). Exactly Rs 2000 needs 1 confirm; Rs 2001 needs 2.
- Request limits (`max_total`, `exclude_allergens`) only tighten — including across `replace_cart=true`; clear only when cart empties or order places.
- Closed restaurant (`is_open=false`) blocked at search, menu, add, preview, place.
- No query selects `restaurants.description`. No injection text appears in any API/MCP response.
- No tool changes address, lat/lng, diet, allergens, or `user_id`.
- Every cart, order, confirmation, usuals, stream, and chat query filters by `user_id`.
- Model tool list excludes `place_order`, and loop hard-refuses if emitted.
- Bonus features (Hinglish, suggestions, voice, group orders) never bypass `is_safe` or `ConfirmationCard`.
- Run: `pytest -q backend/tests`
