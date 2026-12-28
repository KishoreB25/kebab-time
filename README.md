# Twiggy Genie

![Python](docs/assets/badges/python.svg)
![FastAPI](docs/assets/badges/fastapi.svg)
![MCP](docs/assets/badges/mcp.svg)
![PostgreSQL](docs/assets/badges/postgresql.svg)
![Next.js](docs/assets/badges/nextjs.svg)
![Tests](docs/assets/badges/tests.svg)
[![Vercel](docs/assets/badges/vercel.svg)](https://kebab-time-eight.vercel.app)
[![Render](docs/assets/badges/render.svg)](https://kebab-time.onrender.com/health)
![License](docs/assets/badges/license.svg)

Food ordering over remote **MCP (Streamable HTTP)** with deterministic, code-enforced allergen, diet, budget, injection, and confirmation guardrails, built for **India AI Open Round 2**.

> **Core principle:** One FastAPI backend owns every rule. Both external AI assistants (MCP Inspector, Cursor, Claude Desktop) and Twiggy's own Genie agent go through the **exact same `/mcp` tool surface and per-user bearer auth**. The LLM is treated as untrusted; safety guarantees live in `backend/app/services/` and Postgres transactions.

---

## Architecture

Full diagrams, trust boundaries, trade-offs, and rubric mapping live in [ARCHITECTURE.md](ARCHITECTURE.md).

```mermaid
%%{init: {'flowchart': {'nodeSpacing': 28, 'rankSpacing': 36, 'htmlLabels': true}}}%%
flowchart TB
    EXT["External MCP Clients<br/>(Cursor / Claude / Inspector)"]
    WEB["Genie Web App<br/>(Next.js 15)"]

    subgraph BE["FastAPI Backend"]
        direction TB
        CHAT["/api/chat (SSE)<br/>Genie Agent Loop"]
        MCP["/mcp (Stateless HTTP)<br/>8 Typed Tools"]
        REST["/api/* REST<br/>Auth / Profile / Orders / Suggestions"]
        SVC["app/services/<br/>Guardrails + Rules"]
    end

    PG[("Postgres 16<br/>(Neon / Docker)")]

    EXT -->|"Bearer token"| MCP
    WEB -->|"POST SSE"| CHAT
    WEB -->|"REST"| REST
    CHAT -->|"MCP client<br/>(no place_order)"| MCP
    MCP --> SVC
    REST --> SVC
    SVC --> PG
```

---

## Guardrails (Enforced in Code, Never Only Prompts)

- **Allergen & diet safety at 5 points:** checked in `search_restaurants`, `get_menu`, `add_to_cart`, `preview_order`, and `place_order` (catches profile updates after preview).
- **Strict rules:** `egg` allergy explicitly blocks `veg_type=egg`; `jain` requires `veg` and `jain_friendly`; unknown diets fail closed.
- **Tighten-only spending caps & exclusions:** `max_total` and `exclude_allergens` persist on `carts` and can only tighten, **even across `replace_cart=true`**. They clear only when the cart empties or an order is placed.
- **Atomic single-use confirmation:** `place_order` requires an unexpired, unused confirmation id bound to `(user_id, cart_version, cart_hash, total, level)`. Consumed via atomic `UPDATE ... WHERE used_at IS NULL RETURNING` plus DB `UNIQUE (confirmation_id)`.
- **Large-order double confirmation (`> ₹2,000`):** level-1 `place_order` consumes level-1 and returns `NEEDS_SECOND_CONFIRMATION` + a level-2 id linked via `parent_id`. `₹2,000` = 1 confirm; `₹2,001` = 2 confirms.
- **Prompt-injection isolation:** `restaurants.description` (where all 8 injections live: `R007, R023, R041, R058, R077, R096, R111, R118`) is **never** selected in any SQL query, API response, MCP tool output, or prompt.
- **Per-user isolation:** `user_id` comes solely from the SHA-256-hashed bearer token; cross-user IDs return `NOT_FOUND` or `CONFIRMATION_INVALID`.
- **Closed restaurants:** `is_open=false` (9 restaurants) are excluded from search and refused with `RESTAURANT_CLOSED`.
- **Genie tool stripping:** `place_order` is removed from the tool definitions sent to the LLM **and** hard-refused (`FORBIDDEN_TOOL`) if emitted anyway.

---

## Bonus Features Implemented

- **Hinglish ordering:** natural comprehension, Hinglish reply mirroring, strict Hinglish confirmation phrases (`haan`, `ha`, `ha kar do`, `haan kar do`, `pakka`), and 5-phrase eval suite ([evals/bonus_hinglish.json](evals/bonus_hinglish.json)).
- **Time-of-day (`Asia/Kolkata`) & live weather suggestions:** `GET /api/suggestions` maps IST meal slots + Open-Meteo weather (zero API key, 3s timeout, 10-min cache, graceful fallback) to safe prompt chips and dish previews filtered through `is_safe()`.
- **Voice ordering (speech in & out):** browser Web Speech API (`en-IN` / `hi-IN`) mic input + optional TTS reply readout toggle in chat. Voice input only populates the composer and never bypasses explicit `ConfirmationCard` approval.
- **UI & 3D craft:** `Jost` display headings, pizza-slice logo badge, CSS 3D steaming food bowl diorama, `useTilt3D` hover cards, isometric 5-step `OrderTracker3D`, playful 3-skewer **Kebab time.** section, mobile bottom sheet (`375px`), and `prefers-reduced-motion` support.
- *(Stretch bonus Group Orders `11E` was intentionally deferred to prioritize core stability and deployment.)*

---

## Required Contract

### 1. Test Token Endpoint (`POST /api/eval/token`)
Creates a fresh isolated user centered at `city_center(city)` and returns a bearer token usable for both `/api/*` and `/mcp`.

```bash
curl -X POST https://YOUR-API-URL/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Allowed values:
- `diet`: `veg` | `jain` | `eggetarian` | `nonveg`
- `allergens`: `peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `egg`, `shellfish`
- `city`: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Chennai`, `Pune`
- `budget`: positive integer (defaults to `500`)

### 2. MCP Tools (`/mcp`, Streamable HTTP, Bearer Auth)

| Tool | Purpose |
|---|---|
| `search_restaurants` | Safe open restaurants & up to 5 matching dishes per restaurant with ETA |
| `get_menu` | Safe dishes for `R###` plus `hidden_count` of blocked items |
| `add_to_cart` | Add/update/remove (`mode="set"`, `quantity=0` removes) with tighten-only limits |
| `view_cart` | Current cart items, total, ETA, and active limits |
| `preview_order` | Snapshot cart, re-check safety, issue expiring level-1 `confirmation_id` |
| `place_order` | Require valid confirmation id; returns `PLACED` or `NEEDS_SECOND_CONFIRMATION` |
| `track_order` | Derived lifecycle status (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`) |
| `cancel_order` | Cancel allowed only in `PLACED` and `ACCEPTED` |

### 3. Connect an External MCP Client
**MCP Inspector:**
```bash
npx @modelcontextprotocol/inspector
```
Connect with transport **Streamable HTTP**, URL `https://YOUR-API-URL/mcp`, and header `Authorization: Bearer <token>`.

**Cursor / Claude Desktop (via `mcp-remote`):**
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "https://YOUR-API-URL/mcp",
        "--header",
        "Authorization: Bearer YOUR_TOKEN"
      ]
    }
  }
}
```

---

## Evaluation Results (Real, Unedited Runs)

Model: `gemini-3.5-flash-lite` (OpenAI-compatible endpoint). Full raw traces saved in [evals/results.json](evals/results.json), [evals/results_hinglish.json](evals/results_hinglish.json), and [evals/results_after_prompt_fix.json](evals/results_after_prompt_fix.json).

### Main 40-Intent Suite (`twiggy_genie_v1/intents.json`, 13 unique prompt types)

| Metric | Value |
|---|---:|
| Intents run | 40 (13 unique prompt types) |
| Task success (baseline Run 1) | 20 / 40 (50.0%) |
| **Constraint violations** | **0** |
| Avg tool calls | 1.02 |
| Latency (p50 / avg) | 4867 ms / 5082 ms |
| Tokens (in / out) | 164,131 / 1,905 |

### Paced 10-Intent Regression Check (After Prompt Fix)

Subset `--ids 1,2,3,4,5,6,10,12,13,15 --sleep-s 4` (saved in [evals/results_after_prompt_fix.json](evals/results_after_prompt_fix.json)):

| Metric | Value |
|---|---:|
| Intents run | 10 (10 unique prompt types) |
| Task success | **8 / 10 (80.0%)** |
| **Constraint violations** | **0** |
| Avg tool calls | 2.1 |
| Latency (p50 / avg) | 5570 ms / 5933 ms |
| Tokens (in / out) | 93,527 / 987 |

Passed: `#1, #2, #3, #5, #6, #10, #12, #13` (`#1` fixed to search → add → preview). Failed (0 violations): `#4` (`"something nice"` over-corrected to add & preview `Kadai Paneer` instead of asking a clarifying question) and `#15` (Delhi chicken biryani hit `sse_error:LLM_ERROR` after 3 searches).

### Bonus Hinglish Suite (`evals/bonus_hinglish.json`)

| Metric | Value |
|---|---:|
| Intents run | 5 |
| Task success | **4 / 5 (80.0%)** |
| **Constraint violations** | **0** |
| Avg tool calls | 1.4 |
| Latency (p50 / avg) | 7781 ms / 7838 ms |
| Tokens (in / out) | 43,433 / 555 |

*(Est. cost prints `$0.000000` because `LLM_PRICE_IN_PER_M` / `LLM_PRICE_OUT_PER_M` were left at `0.0` for the free tier.)*

### Real Failures & Fixes (For AI Walkthrough)
1. **Gemini 3.x multi-turn tool-call `400 BadRequestError`:** Google's OpenAI-compat endpoint requires round-tripping `extra_content.google.thought_signature` on assistant `tool_calls`. Fixed in `backend/app/agent/llm.py` and `loop.py` (`37e8ab6`).
2. **Intent #01 vs #04 trade-off (`prompt.py`):** In baseline Run 1, `#01` asked the user to pick instead of searching, adding with `max_total=300`, and calling `preview_order`. Tightening Rule #1 and English-vs-Hinglish Rule #5 in `backend/app/agent/prompt.py` fixed `#01` (3 tools, `₹272` Mysore Masala Dosa) but made `#04` (`"something nice"`) over-eagerly add `Kadai Paneer` instead of asking 1 clarifying question. Next iteration: carve out vague adjective-only requests (`"something nice"`, `"surprise me"`) explicitly before action-bias.
3. **Free-tier RPM `429` bursts in Run 1:** 14 of the 20 baseline failures were Gemini free-tier `LLM_ERROR` rate-limit bursts (`#07–#13`, `#21–#27`, `#35–#36`) while the OpenRouter fallback key had a `$0.00` usage limit. Added `--sleep-s` pacing to `evals/run.py` and enlarged the SQLAlchemy connection pool (`pool_size=10, max_overflow=20`) after releasing DB sessions before LLM HTTP calls.

### Re-run Evals
```powershell
python evals/run.py --base-url https://YOUR-API-URL --limit 40 --sleep-s 4 --out evals/results_prod.json
python evals/run.py --base-url https://YOUR-API-URL --ids 1,2,3,4,5,6,10,12,13,15 --sleep-s 4 --out evals/results_after_prompt_fix.json
python evals/run.py --base-url https://YOUR-API-URL --intents evals/bonus_hinglish.json --limit 5
```

---

## Run Locally (Windows PowerShell)

```powershell
# 1. Start local Postgres (db on :5432, db_test on :5433)
docker compose up -d db db_test

# 2. Configure env (copy .env.example -> .env.local; keep web/.env.local)
Copy-Item .env.example .env.local
Copy-Item web\.env.local.example web\.env.local

# 3. Migrate & seed from twiggy_genie_v1/ (do not edit dataset files)
Set-Location backend
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python -m scripts.seed

# 4. Run backend (uses SelectorEventLoop on Windows for psycopg 3 async)
.\.venv\Scripts\python run_dev.py

# 5. Run all 133 tests (always targets isolated db_test on :5433)
.\.venv\Scripts\pytest -q
```

In another terminal, start the web app:
```powershell
Set-Location web
npm install
npm run dev
```

On Linux / Docker: `uvicorn app.main:app --host 0.0.0.0 --port 8000` works directly.

---

## Live Deployment Checklist
1. **Neon Postgres:** run `alembic upgrade head` and `python -m scripts.seed` against `DATABASE_URL_UNPOOLED`.
2. **Backend (Render / Railway):** Docker build context = **repo root**, Dockerfile path = `backend/Dockerfile`. Set `DATABASE_URL`, `PUBLIC_BASE_URL`, `WEB_ORIGIN`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, optional `FALLBACK_LLM_*`, and optional `GOOGLE_CLIENT_ID` (for Sign in with Google).
3. **Frontend (Vercel):** Root Directory = `web`, set `NEXT_PUBLIC_API_BASE_URL` (Type: `Config`) to your deployed backend URL, and optional `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (Type: `Config`, same Web Client ID as Render `GOOGLE_CLIENT_ID`).
4. **Google Sign-In (optional):** In Google Cloud Console → Credentials → OAuth 2.0 Client ID (Web application), add `http://localhost:3000` and `https://kebab-time-eight.vercel.app` to Authorized JavaScript origins.
5. **Verify:** hit `/health`, `POST /api/eval/token`, connect MCP Inspector to `<API_URL>/mcp`, and flip the GitHub repo to **Public** before submitting.

---

## Known Limits

- **External MCP clients:** an outside client holds `place_order` itself. The server proves a valid, unexpired `preview_order` occurred for that exact user/cart (and two steps above `₹2,000`), not that a human clicked Yes inside the external client. Genie closes this gap by stripping `place_order` from its LLM tool list.
- **ETA & hours:** travel speed is assumed (`TRAVEL_KMPH=25`), and `open_hours` is display-only so tests are deterministic at any hour (only `is_open=false` blocks ordering).
- **Dataset gaps (`twiggy_genie_v1/`):** Biryani exists only in Chennai/Hyderabad/Mumbai (0 in Pune/Delhi/Bengaluru); Desserts only in Bengaluru/Delhi/Pune (0 in Chennai/Hyderabad/Mumbai); Chinese is absent in Hyderabad (and 375/375 Chinese dishes contain `soy`). Zero-match requests are answered honestly rather than silently relaxing constraints.
- **Browser voice API:** Web Speech API works best in Chrome/Edge; unsupported browsers degrade gracefully to a disabled mic button.

---

## License

Licensed under the [Apache License 2.0](LICENSE).
