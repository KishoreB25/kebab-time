# Phase 01: Init, Scaffold, and First Live Deploy

- **Time:** 1.5 h (Finish by `H1.5`)
- **Depends on:** None
- **Rubric:** Engineering (early deploy risk elimination)
- **Type:** Mandatory

## Read First
- `AGENTS.md`, `ARCHITECTURE.md`, `docs/TRD.md`

## Antigravity Workflow
- Call `update_steps` with scaffold → backend/health → docker/web → deploy → verify.
- Keep `twiggy_genie_v1/` **untouched in place** (do NOT move or edit dataset files).
- Note local dev Python is `3.11.9` (`pyproject.toml` uses `requires-python = ">=3.11,<3.13"`).

## Files to Create / Modify
- `.gitignore`, `.env.example`, `docker-compose.yml` (Postgres `db` + `db_test`)
- `backend/pyproject.toml`, `backend/Dockerfile`
- `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/main.py`
- `backend/tests/test_health.py`
- `web/` (Next.js App Router + TypeScript + Tailwind starter page showing `"Twiggy Genie — scaffold live"`)

## Implementation Steps
1. Verify `twiggy_genie_v1/{restaurants.json,dishes.json,intents.json}` exist untouched.
2. Create `backend/pyproject.toml` with pinned/bounded deps:
   `fastapi`, `uvicorn[standard]`, `sqlalchemy[asyncio]`, `psycopg[binary]`, `alembic`, `pydantic-settings`, `argon2-cffi`, `httpx`, `openai`, `mcp==2.4.1`, `pytest`, `pytest-asyncio`.
   *(Ask user only if adding extra packages beyond `docs/TRD.md`.)*
3. Implement `app/config.py` using `pydantic-settings` for all env vars listed in `docs/TRD.md` (`DATABASE_URL`, `TEST_DATABASE_URL`, `PUBLIC_BASE_URL`, `WEB_ORIGIN`, `LLM_*`, `CONFIRM_TTL_SECONDS=300`, `SIM_STEP_SECONDS=30`, `TRAVEL_KMPH=25`, `WEATHER_ENABLED=true`, `EVAL_TOKEN_RATE_LIMIT_PER_MIN=120`).
4. Implement `app/main.py` with `GET /health` returning `{"ok": true}` and strict CORS using `WEB_ORIGIN`.
5. Add `.gitignore` (`.env`, `.env.local`, `node_modules`, `.venv`, `__pycache__`, `.next`, `.pytest_cache`, `evals/results.local.json`), `.env.example` (no real secrets), `docker-compose.yml` (Postgres 16 for dev + test DBs), and `backend/Dockerfile` (`python:3.12-slim`).
6. Create minimal `web/` Next.js + TypeScript + Tailwind app with a single placeholder landing route.
7. Provision **Neon** Postgres, deploy `backend/` to **Render/Railway**, and deploy `web/` to **Vercel** early so CORS/Docker/env bugs surface on Hour 1.

## Tests (Required Before Done)
- `backend/tests/test_health.py`:
  - `test_health_ok`: `GET /health` returns HTTP `200` and exact body `{"ok": true}`.
  - `test_no_wildcard_cors_with_credentials`: confirms `WEB_ORIGIN` drives CORS.
- Commands:
  ```powershell
  cd backend; pytest -q tests/test_health.py
  git ls-files | Select-String '^\.env$'    # must print nothing
  cd web; npm run build
  ```

## Done When
- Local `pytest -q tests/test_health.py` passes and `web` builds cleanly.
- Public `/health` URL returns `{"ok": true}`, Vercel URL loads, GitHub repo is **public**, and `.env` is untracked.
- Commit: `chore: scaffold and deploy skeleton`

## Walkthrough Prep
- Why deploy a skeleton in Hour 1 instead of Hour 24? (Eliminates Render/Docker/Neon/Vercel/CORS surprises before grading pressure.)
