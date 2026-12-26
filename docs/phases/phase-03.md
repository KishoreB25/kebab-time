# Phase 03: Auth, Profile, MCP Tokens, and `/api/eval/token`

- **Time:** 2.0 h (Finish by `H5.5`)
- **Depends on:** Phase 02
- **Rubric:** Auth & data model (`10 pts`) + Required automated-test contract
- **Type:** Mandatory

## Read First
- `docs/TRD.md` (Required Eval Token Contract & Security Baseline), `docs/DB_SCHEMA.md`

## Antigravity Workflow
- Call `update_steps`. Add `# WHY:` comments on token hashing, Argon2, and `NOT_FOUND` vs `403` isolation choices.
- Run `guardrail-review` after finishing to verify identity isolation rules.

## Files to Create / Modify
- `backend/app/schemas.py` (`Diet`, `Allergen`, `City` enums, Auth/Profile/EvalToken Pydantic models)
- `backend/app/auth.py` (Argon2id hashing, `issue_token`, `resolve_token`, `revoke_token`, `require_user` FastAPI dependency, lightweight IP rate limiter)
- `backend/app/api/__init__.py`, `backend/app/api/auth.py`
- `backend/app/main.py` (register auth router)
- `backend/tests/test_auth.py`

## Implementation Steps
1. Define strict Pydantic enums in `app/schemas.py`:
   - `Diet`: `veg`, `jain`, `eggetarian`, `nonveg`
   - `Allergen`: `peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `egg`, `shellfish`
   - `City`: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Chennai`, `Pune`
   - Unknown values return HTTP `422` (no silent coercion).
2. Implement `app/auth.py`:
   - `argon2.PasswordHasher()` for signup/login password hashing.
   - `issue_token(session, user_id, kind) -> str`: generates `secrets.token_urlsafe(32)`, stores **only** `sha256(token).hexdigest()` + `token[:8]` prefix + expiry (`session`: 7d, `mcp`: 30d, `eval`: 1d). `# WHY: DB leak must not yield usable bearer tokens.`
   - `resolve_token(session, raw_token) -> UUID | None`: hashes token, checks `revoked_at IS NULL AND expires_at > now()`. Shared by **both** REST and MCP.
   - `require_user`: FastAPI dependency reading `Authorization: Bearer <token>`; missing/invalid/expired/revoked → `401`.
3. Implement REST routes in `app/api/auth.py`:
   - `POST /api/auth/signup` (creates user + default profile at `city_center`; duplicate email → `409`; returns session token).
   - `POST /api/auth/login` (wrong email/password → identical `401` message to prevent enumeration).
   - `GET /api/me/profile`, `PUT /api/me/profile` (updates only authenticated user's profile; never accepts `user_id` in body).
   - `POST /api/me/mcp-token` (returns raw token once + prefix), `GET /api/me/mcp-tokens` (metadata/prefixes only, never raw/hash), `DELETE /api/me/mcp-token/{prefix}` (sets `revoked_at`).
   - `POST /api/eval/token`: exact contract from `docs/TRD.md` (`allergens` default `[]`, `budget` default `500`), creates fresh user (`is_eval=true`) centered at `city_center(city)`, returns `{"token": "..."}`. Rate-limited generously (`EVAL_TOKEN_RATE_LIMIT_PER_MIN=120`) so judge suites never throttle.

## Tests (Required Before Done)
- `backend/tests/test_auth.py`:
  - `test_signup_login_roundtrip`: signup → `201`, login → `200`, wrong password → `401`, duplicate email → `409`.
  - `test_missing_invalid_expired_revoked_token`: all return `401`.
  - `test_raw_token_not_stored_in_db`: raw token string does NOT exist anywhere in `api_tokens`.
  - `test_mcp_token_issue_list_revoke`: raw token returned once; list returns prefix only; after revoke returns `401`.
  - `test_eval_token_contract_and_isolation`: two calls create two distinct users; each `GET /api/me/profile` sees only its own diet/allergens/city/budget.
  - `test_eval_token_all_four_diets`: `veg`, `jain`, `eggetarian`, `nonveg` all accepted (`200`).
  - `test_eval_token_validation_422`: allergen typo `"peanuts"` → `422`; unknown city `"Narnia"` → `422`; unknown diet `"keto"` → `422`; `budget <= 0` → `422`.
  - `test_eval_token_defaults`: omitting `allergens` and `budget` sets `[]` and `500`.
  - `test_eval_token_rate_limit`: exceeding configured limit returns `429`.
- Command: `cd backend; pytest -q tests/test_auth.py`

## Done When
- All `test_auth.py` tests pass.
- `curl -X POST <DEPLOYED_URL>/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'` returns a working `{"token": "..."}`.
- Commit: `feat: auth, profile, mcp tokens, and eval token`

## Walkthrough Prep
- Why store `sha256(token)` instead of the raw token, and why Argon2 for passwords instead of SHA-256? (High-entropy random tokens don't need slow hashing, just leak resistance; low-entropy passwords need memory-hard Argon2.)
