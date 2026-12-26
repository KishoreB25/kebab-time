# ARCHITECTURE.md: Twiggy Genie

Food ordering over remote MCP (Streamable HTTP) with deterministic code-enforced guardrails, a streaming Genie web agent, and full rubric alignment for India AI Open Round 2.

> **Core design principle:** One backend owns every business and safety rule. Both external AI assistants (Cursor, Claude Desktop, MCP Inspector) and Twiggy's own Genie web agent go through the **exact same `/mcp` tool surface and bearer-token auth**. The LLM is treated as untrusted; safety guarantees live in `backend/app/services/` and Postgres transactions.

---

## 1. System Architecture

```mermaid
flowchart TB
    subgraph Clients["Clients & Entrypoints"]
        EXT["External AI Assistants<br/>(Cursor, Claude Desktop, MCP Inspector)"]
        WEB["Genie Web App (Next.js)<br/>Streaming Chat • ToolTrace • Live Cart<br/>3D Visuals • Voice (Web Speech API)"]
    end

    subgraph API["Single FastAPI Service (backend/)"]
        CHAT["POST /api/chat (SSE)<br/>POST /api/chat/confirm"]
        AGENT["Genie Agent Loop<br/>(Own loop, max 8 tool calls,<br/>excludes place_order)"]
        MCP["/mcp — Stateless Streamable HTTP<br/>8 Typed MCP Tools (mcp==2.4.1)<br/>Identity from Bearer Token ONLY"]
        REST["/api/* REST Wrappers<br/>auth • profile • eval/token<br/>restaurants • cart • orders • stream • suggestions"]
        SVC["app/services/ (Single Source of Truth)<br/>guardrails • search • cart • orders<br/>eta • suggestions • usuals"]
    end

    subgraph External["Optional Zero-Key External API"]
        METEO["Open-Meteo Weather API<br/>(3s timeout, cached, fallback safe)"]
    end

    subgraph Data["Data Layer"]
        PG[("Postgres (Neon / Docker)<br/>users • profiles • api_tokens<br/>restaurants • dishes • carts • cart_items<br/>confirmations • orders • order_items<br/>chat_messages • [bonus] group_orders")]
    end

    EXT -->|"Bearer token"| MCP
    WEB -->|"HTTPS + SSE (fetch stream)"| CHAT
    WEB -->|"HTTPS REST + SSE tracking"| REST
    CHAT --> AGENT
    AGENT -->|"MCP Client w/ user bearer token<br/>(place_order excluded from LLM)"| MCP
    CHAT -->|"Human click / strict 'yes' only"| MCP
    MCP --> SVC
    REST --> SVC
    SVC --> PG
    SVC -.->|"Optional read-only weather"| METEO
```

---

## 2. Layer Responsibilities

| Layer | Responsibility | Talks to | Contract / Notes |
|---|---|---|---|
| **Web app (Next.js)** | Streaming chat, visible collapsible tool calls, live cart panel, confirmation cards, optional Voice I/O, tasteful 3D visuals, mobile bottom sheet | `/api/chat`, `/api/chat/confirm`, `/api/*` | Event-driven via `fetch` SSE (not `EventSource`, since chat uses `POST`) |
| **External assistants** | Cursor, MCP Inspector, or Claude Desktop ordering on behalf of a user | `/mcp` with bearer token | Same tools, schemas, and guardrails as Genie |
| **Genie agent** | Custom, explainable LLM tool loop; **acts as an MCP client of our own `/mcp`** | `/mcp` with user's bearer token | Sees 7 tools (`place_order` stripped before LLM call); max 8 calls/turn |
| **MCP server** | Exposes the 8 required typed tools over stateless Streamable HTTP (`json_response=True`) | `app/services/` | `user_id` comes **only** from `get_access_token()`, never from tool args |
| **REST API** | Thin wrapper for web UI, auth, automated eval token creation, live order tracking SSE, and tests | `app/services/` | Includes required `POST /api/eval/token` |
| **Services + guardrails** | Search, cart, ordering, ETA, order simulator, allergen/diet/budget rules, suggestions | Postgres (+ optional Open-Meteo) | **Written once**; neither REST nor MCP duplicates rules |
| **Postgres** | Users, profiles, hashed tokens, catalogue, carts, confirmations, orders, chat history, (optional) group orders | Used only by services | Dataset IDs (`R001`–`R120`, `D0001`–`D3000`) preserved unchanged |

---

## 3. End-to-End Safe Order Flow

```mermaid
sequenceDiagram
    actor User
    participant Web as Genie Web / External Client
    participant Agent as Genie Agent Loop
    participant MCP as /mcp (Bearer Auth)
    participant Svc as Services + Guardrails
    participant DB as Postgres

    User->>Web: "Order something spicy under ₹300, no peanuts"
    Web->>Agent: POST /api/chat (SSE)
    Agent->>MCP: search_restaurants(min_spice=3, max_price=300, max_eta_minutes=30)
    MCP->>Svc: resolve user_id from token; load profile (veg, peanut)
    Svc->>DB: SELECT (NO description column) + filter is_open & is_safe
    DB-->>Svc: Safe matching restaurants & dishes + computed ETA
    Svc-->>Agent: Typed SearchResult (zero unsafe dishes, zero injections)

    Agent->>MCP: add_to_cart(dish_id, qty=1, max_total=300)
    MCP->>Svc: LOCK cart FOR UPDATE; re-check is_open, is_safe, tighten max_total=300
    Svc->>DB: UPSERT cart_items; bump cart.version
    Svc-->>Web: SSE cart event (live cart updates immediately)

    Agent->>MCP: preview_order(max_total=300)
    MCP->>Svc: Re-check safety + open + limits; compute canonical cart_hash
    Svc->>DB: INSERT confirmations (level=1, TTL=300s, used_at=NULL)
    Svc-->>Web: SSE confirmation card (items, total, ETA, warnings, countdown)

    Note over Agent,User: Agent stops — LLM does NOT have place_order
    User->>Web: Clicks Confirm (or sends exact "yes" / "haan")
    Web->>MCP: place_order(confirmation_id)
    MCP->>Svc: BEGIN TX; LOCK cart; verify owner, unused, unexpired, version, hash, is_safe, is_open
    alt total > ₹2,000 and level == 1
        Svc->>DB: Consume level-1 id; INSERT level-2 confirmation (parent_id=level-1)
        Svc-->>Web: NEEDS_SECOND_CONFIRMATION + level-2 card
        User->>Web: Second explicit confirm
        Web->>MCP: place_order(level_2_id)
    end
    Svc->>DB: UPDATE confirmations SET used_at=now() WHERE used_at IS NULL RETURNING
    Svc->>DB: INSERT orders & order_items; clear cart & limits; COMMIT
    Svc-->>Web: PLACED (order_id, derived status, ETA)
```

---

## 4. Trust Boundaries & Defense-in-Depth

The LLM and external restaurant text are both **untrusted**.

| Threat | Defense Layer(s) | Where Enforced |
|---|---|---|
| Allergen / diet leak (e.g., peanut, soy in Chinese, `veg_type=egg` brownie) | Pure `is_safe()` checked at **5 points**: search, menu, add, preview, place (catches profile edits after preview) | `services/guardrails.py` |
| Budget cap bypass (e.g., `"under ₹300"` then sneaking expensive item or `replace_cart=true`) | `cart.max_total` & `cart.exclude_allergens` stored in DB and **tighten-only** (only clear when cart empties or order places) | `services/cart.py` |
| Prompt injection in restaurant descriptions (all 8 injected rows: `R007, R023, R041, R058, R077, R096, R111, R118`) | 1) `description` column is **never selected** into any SQL query, API schema, MCP tool output, or prompt<br/>2) No tool accepts `address`, `lat`, `lng`, `profile`, or `user_id`<br/>3) Prompt treats all tool output strictly as data<br/>4) Order placement requires a valid server-issued confirmation id | `services/search.py`, `mcp/server.py`, `agent/prompt.py` |
| Skipping confirmation / replaying confirmation / double-submit race | Random confirmation id bound to `(user_id, cart_version, cart_hash, total, level, expires_at)`. Atomic `UPDATE ... WHERE used_at IS NULL RETURNING` inside the order transaction + `UNIQUE (confirmation_id)` on `orders` | `services/orders.py`, `DB_SCHEMA.md` |
| Large order (`> ₹2,000`) | First `place_order` on level-1 id consumes it and returns `NEEDS_SECOND_CONFIRMATION` + level-2 id linked via `parent_id`. Only level-2 places. Boundary: `₹2,000` = 1 confirm, `₹2,001` = 2 confirms | `services/orders.py` |
| Cross-user data access (IDOR) | `user_id` derived only from SHA-256 hashed bearer token. Every cart, order, confirmation, and chat query filters by `user_id`; not-yours and not-found both return `NOT_FOUND` | `auth.py`, all services |
| Closed restaurant ordering | `is_open = false` (9 restaurants) excluded from search and refused with `RESTAURANT_CLOSED` at menu, add, preview, and place | `services/search.py`, `cart.py`, `orders.py` |
| Model calling `place_order` prematurely in Genie | Tool stripped from LLM's tool list AND explicitly blocked if ever emitted by a hallucinating model. Triggered only by `POST /api/chat/confirm` or strict whole-message yes | `agent/loop.py`, `agent/confirm.py` |

### Honest Limitation (State Clearly in README & Walkthrough)
External MCP clients (Cursor, Claude Desktop, MCP Inspector, automated test runners) hold the `place_order` tool directly. Our server **cryptographically and transactionally proves** that:
1. A valid, unexpired `preview_order` happened for that exact user, cart version, and hash.
2. Any order `> ₹2,000` passed through a two-step level-1 → level-2 confirmation sequence.

It **cannot prove** that a human clicked "Yes" inside an untrusted external client. Inside **Genie**, we close that gap completely because the LLM never receives `place_order`.

---

## 5. Key Trade-Offs (Walkthrough Ready)

| Decision | Benefit | Cost / Limitation |
|---|---|---|
| **One FastAPI service** for `/api` + `/mcp` | Shared code/process, simpler deploy, zero internal network hop | API and agent cannot autoscale independently |
| **Stateless Streamable HTTP MCP**, state in Postgres | Survives restarts/deploys, trivial horizontal scaling, matches serverless/Render free tier | One DB read/write round-trip per tool call |
| **Custom agent loop** (no LangGraph/framework) | ~150 readable lines; author can explain every retry, guardrail, and SSE event | We own streaming, retries, and tool-schema adaptation |
| **Derived order status** from `placed_at` | Zero background worker, deterministic testing with injected clock | Real restaurant webhooks are out of scope |
| **Keep `twiggy_genie_v1/` untouched** | Original dataset provenance and IDs stay intact | Non-default path compared to generic `data/` |
| **`open_hours` display-only** | Reproducible automated tests at any hour of the day | Doesn't simulate closing time dynamically |
| **CSS 3D / lightweight visuals first** | Zero extra bundle bloat, instant SSR, mobile-friendly, respects reduced motion | Less flashy than a full custom WebGL world unless Three.js opt-in is enabled |
| **Web Speech API + Open-Meteo** (bonus) | Live voice & weather suggestions with zero API keys or billing risk | Browser support varies (Chrome/Edge best); Open-Meteo may time out (falls back cleanly) |

---

## 6. Rubric-to-Architecture Traceability

| Area | Pts | Where It Lives | Verified By |
|---|---:|---|---|
| Auth & data model | 10 | `auth.py`, `models.py`, `alembic/`, `api/auth.py` | `test_schema.py`, `test_auth.py` (isolation, hashing, 401/409/422) |
| Commerce API | 15 | `services/{search,cart,eta,orders}.py`, `api/commerce.py` | `test_search.py`, `test_cart.py`, `test_orders.py` |
| MCP server | 20 | `mcp/server.py`, `TransportSecuritySettings` | `test_mcp.py` (live HTTP) + MCP Inspector / Cursor screenshot |
| Agent quality | 20 | `agent/{loop,prompt,confirm,llm}.py` | `test_agent.py` (scripted fake LLM) + live intent tests |
| Guardrails (15 hidden tests) | 15 | `services/{guardrails,cart,orders}.py` | `test_guardrails.py`, `test_attacks.py` (allergen, diet, ₹2k, concurrency, injection) |
| Evals | 10 | `evals/run.py`, `evals/results.json` | 40-intent end-to-end eval + per-intent-type honesty breakdown |
| Engineering | 10 | Deploy (Render/Railway + Vercel + Neon), `README.md`, `ARCHITECTURE.md`, tests | Fresh-clone smoke, prod `/mcp` test, secret scan |
| Bonus (capped at 100 total) | +30 | Hinglish (`agent/prompt.py`, `confirm.py`), Time/Weather (`services/suggestions.py`), Voice (`VoiceButton.tsx`), G2 Usuals (`services/usuals.py`), G3 Live SSE (`GET /api/orders/{id}/stream`), Stretch Group Orders (`phase-11-bonus.md`) | `evals/run_hinglish.py`, `test_suggestions.py`, `test_stream.py`, Playwright voice/UI check |

---

## 7. Deployment Topology

- **Database:** Neon Postgres (seeded from `twiggy_genie_v1/` via Alembic + `scripts/seed.py`)
- **Backend (`/api` + `/mcp`):** Render or Railway Docker container (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`)
  - Must configure `PUBLIC_BASE_URL` and MCP `TransportSecuritySettings(allowed_hosts=...)` so remote Streamable HTTP requests are accepted outside localhost.
  - Note: wake free-tier instance before judging.
- **Web App:** Vercel (`NEXT_PUBLIC_API_BASE_URL` pointing to deployed backend; backend `WEB_ORIGIN` locked to Vercel URL + local dev origin).
