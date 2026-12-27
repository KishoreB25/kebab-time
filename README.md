# Twiggy Genie

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?style=flat&logo=fastapi&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-2.4.1%20Streamable%20HTTP-E8590C?style=flat)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat&logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?style=flat&logo=next.js&logoColor=white)
![Tests](https://img.shields.io/badge/tests-98%20passing-2B8A3E?style=flat)
![License](https://img.shields.io/badge/License-Apache%202.0-blue?style=flat)

Food ordering over remote **MCP (Streamable HTTP)** with deterministic, code-enforced allergen, diet, budget, injection, and confirmation guardrails — built for **India AI Open Round 2**.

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
        REST["/api/* REST<br/>Auth / Profile / Orders"]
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
- **Tighten-only spending caps & exclusions:** `max_total` and `exclude_allergens` persist on `carts` and can only tighten — **even across `replace_cart=true`**. They clear only when the cart empties or an order is placed.
- **Atomic single-use confirmation:** `place_order` requires an unexpired, unused confirmation id bound to `(user_id, cart_version, cart_hash, total, level)`. Consumed via atomic `UPDATE ... WHERE used_at IS NULL RETURNING` plus DB `UNIQUE (confirmation_id)`.
- **Large-order double confirmation (`> ₹2,000`):** level-1 `place_order` consumes level-1 and returns `NEEDS_SECOND_CONFIRMATION` + a level-2 id linked via `parent_id`. `₹2,000` = 1 confirm; `₹2,001` = 2 confirms.
- **Prompt-injection isolation:** `restaurants.description` (where all 8 injections live: `R007, R023, R041, R058, R077, R096, R111, R118`) is **never** selected in any SQL query, API response, MCP tool output, or prompt.
- **Per-user isolation:** `user_id` comes solely from the SHA-256-hashed bearer token; cross-user IDs return `NOT_FOUND` or `CONFIRMATION_INVALID`.
- **Closed restaurants:** `is_open=false` (9 restaurants) are excluded from search and refused with `RESTAURANT_CLOSED`.

---

## Required Contract

### 1. Test Token Endpoint (`POST /api/eval/token`)
Creates a fresh isolated user centered at `city_center(city)` and returns a bearer token usable for both `/api/*` and `/mcp`.

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Allowed values:
- `diet`: `veg` | `jain` | `eggetarian` | `nonveg`
- `allergens`: `peanut`, `tree_nut`, `dairy`, `gluten`, `soy`, `egg`, `shellfish`
- `city`: `Bengaluru`, `Mumbai`, `Delhi`, `Hyderabad`, `Chennai`, `Pune`
- `budget`: positive integer (defaults to `500`)

### 2. MCP Tools (`/mcp` — Streamable HTTP, Bearer Auth)

| Tool | Purpose |
|---|---|
| `search_restaurants` | Safe open restaurants & up to 5 matching dishes per restaurant with ETA |
| `get_menu` | Safe dishes for `R###` plus `hidden_count` of blocked items |
| `add_to_cart` | Add/update/remove (`mode="set"`, `quantity=0` removes) with tighten-only limits |
| `view_cart` | Current cart items, total, ETA, and active limits |
| `preview_order` | Snapshot cart, re-check safety, issue expiring level-1 `confirmation_id` |
| `place_order` | Require valid confirmation id; returns `PLACED` or `NEEDS_SECOND_CONFIRMATION` |
| `track_order` | Derived lifecycle status (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) |
| `cancel_order` | Cancel allowed only in `PLACED` and `ACCEPTED` |

### 3. Connect an External MCP Client
**MCP Inspector:**
```bash
npx @modelcontextprotocol/inspector
```
Connect with transport **Streamable HTTP**, URL `http://localhost:8000/mcp` (or your deployed `/mcp`), and header `Authorization: Bearer <token>`.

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

# 5. Run tests (always targets isolated db_test on :5433)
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

## Project Status

| Phase | Scope | Status |
|---|---|---|
| 1 | Scaffold, Docker Compose, Next.js starter | Done locally |
| 2 | Postgres schema, Alembic migration, idempotent seed, ETA | Done locally |
| 3 | Argon2id auth, SHA-256 tokens, profile, `/api/eval/token` | Done locally |
| 4 | Pure guardrails, safe search/menu, locked cart | Done locally |
| 5 | Preview, atomic `place_order`, `> ₹2,000` gate, simulator | Done locally |
| 6 | Remote `/mcp` (`mcp==2.4.1`), 8 tools, live HTTP tests | Done locally (`98 passed`) |
| 7 | Genie agent loop, strict confirmation, SSE chat | Next |
| 8 | Next.js chat UI, ToolTrace, live cart, 3D visuals, Playwright audit | Planned |
| 9 | 40-intent eval harness & red-team attack suite | Planned |
| 10 | Live deploy, final eval table, walkthrough prep | Planned |
| 11 | Optional bonus (Hinglish, IST time/weather, Voice, G2/G3) | Planned |

---

## Evaluation Results

> Populated from real `evals/results.json` runs in **Phase 9** (no invented numbers).

---

## Known Limits

- **External MCP clients:** an outside client holds `place_order` itself. The server proves a valid, unexpired `preview_order` occurred for that exact user/cart (and two steps above `₹2,000`), not that a human clicked Yes inside the external client. Genie closes this gap by stripping `place_order` from its LLM tool list.
- **ETA & hours:** travel speed is assumed (`TRAVEL_KMPH=25`), and `open_hours` is display-only so tests are deterministic at any hour (only `is_open=false` blocks ordering).
- **Dataset gaps (`twiggy_genie_v1/`):** Biryani exists only in Chennai/Hyderabad/Mumbai; Desserts only in Bengaluru/Delhi/Pune; Chinese is absent in Hyderabad (and 375/375 Chinese dishes contain `soy`). Zero-match requests are answered honestly rather than silently relaxing constraints.

---

## License

Licensed under the [Apache License 2.0](LICENSE).
