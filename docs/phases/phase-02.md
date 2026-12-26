# Phase 02: DB Schema, Seed, and ETA

- **Time:** 2.0 h (Finish by `H3.5`)
- **Depends on:** Phase 01
- **Rubric:** Auth & data model (`10 pts` shared w/ Phase 03) + Commerce ETA foundation
- **Type:** Mandatory

## Read First
- `docs/DB_SCHEMA.md`, `twiggy_genie_v1/README.md`

## Antigravity Workflow
- Call `update_steps`. Inspect SQLAlchemy 2 async + `psycopg` 3 API details before writing migrations.
- Seed directly from `twiggy_genie_v1/restaurants.json` and `twiggy_genie_v1/dishes.json`. Do NOT edit them.

## Files to Create / Modify
- `backend/app/db.py` (async engine, `async_sessionmaker`, `get_session` dependency)
- `backend/app/models.py` (SQLAlchemy 2 models matching `docs/DB_SCHEMA.md` including `CHECK` constraints, `token_prefix`, `revoked_at`, `parent_id`, indexes)
- `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_initial.py`
- `backend/app/services/__init__.py`, `backend/app/services/eta.py`
- `backend/scripts/seed.py`
- `backend/tests/conftest.py` (test DB fixture with clean rollback/truncate isolation)
- `backend/tests/test_schema_seed.py`

## Implementation Steps
1. Build `app/models.py` matching `docs/DB_SCHEMA.md` verbatim. Double-check:
   - `dishes.spice_level CHECK (spice_level BETWEEN 0 AND 5)` (**verified:** dataset has 430 dishes with `0`).
   - `restaurants.price_band CHECK (price_band BETWEEN 1 AND 4)` (dataset has 1..3).
   - `confirmations.level CHECK (level IN (1, 2))` + nullable `parent_id` FK.
   - `orders.confirmation_id UNIQUE` (DB-level replay protection).
   - `api_tokens.token_prefix` + nullable `revoked_at`.
2. Generate and inspect Alembic migration `0001_initial.py`. Apply to local Postgres & test DB.
3. Write `backend/scripts/seed.py`:
   - Reads `twiggy_genie_v1/restaurants.json` and `dishes.json`.
   - Idempotent batch upsert (`INSERT ... ON CONFLICT (id) DO UPDATE`) so rerunning preserves exact counts and dataset IDs (`R001`–`R120`, `D0001`–`D3000`).
   - Never alters `restaurants.description` in DB (kept only for dataset completeness; never queried in services).
4. Write `app/services/eta.py`:
   - `haversine_km(lat1, lng1, lat2, lng2) -> float`
   - `eta_minutes(max_prep_minutes: int, distance_km: float, travel_kmph: float = 25.0) -> int` (`math.ceil(prep + dist / kmph * 60)`)
   - `city_center(session, city) -> tuple[float, float]` (mean lat/lng of all restaurants in that city)
5. Run `alembic upgrade head && python scripts/seed.py` against **Neon**.

## Tests (Required Before Done)
- `backend/tests/test_schema_seed.py`:
  - `test_seed_counts`: `120` restaurants, `3000` dishes, `9` closed (`R013..R117`), `6` cities × `20` restaurants.
  - `test_seed_idempotent`: running `seed()` twice keeps exact same counts (`120` / `3000`).
  - `test_dataset_ids_and_quirks`: `R001` (`Bengaluru`, `is_open=True`), `D0001` (`Mysore Masala Dosa`, `veg`, `₹343`, `allergens=[]`), `D0558` (`₹100`), `spice_level=0` exists, `Chinese` 375/375 contain `soy`, Chocolate Brownie 63/63 are `veg_type=egg`.
  - `test_db_constraints`: rejects `spice_level=6`, `price=0`, `quantity=51`, duplicate `orders.confirmation_id`.
  - `test_haversine_and_eta`: same point → `0.0`; known distance rounds up with `math.ceil`.
  - `test_city_center`: Bengaluru mean coordinates lie within dataset bounding box.
- Command: `cd backend; pytest -q tests/test_schema_seed.py`

## Done When
- Local dev, local test, and Neon DBs are migrated and seeded.
- All Phase 2 tests pass; second seed run leaves counts unchanged.
- Commit: `feat: schema, seed, and eta service`

## Walkthrough Prep
- Why store `orders.placed_at` instead of a mutable `status` column? (Derived status eliminates background workers and makes time-based tests deterministic.)
- Why is `orders.confirmation_id UNIQUE` in the DB even though we also check in Python? (Defense-in-depth against concurrent race conditions.)
