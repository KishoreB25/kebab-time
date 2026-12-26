# PRD: Twiggy Genie

## Goal
Order food from any MCP assistant (Claude Desktop, Cursor, MCP Inspector) or from Twiggy's own Genie web app — **"right, safely, every time"**.
India AI Open Round 2 (30-hour hackathon). **Final score = 50% project + 50% AI walkthrough**, ranked within level.

## Users
- A diner with a diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergens, city, address, and default budget.
- An external MCP client acting for that diner (Inspector, Cursor, Claude Desktop).
- The judges' automated tests (**15 hidden ordering tasks on `/mcp`**: allergen traps, budget traps, injected descriptions).

## Evaluation Rubric (100 core + up to 30 bonus, capped at 100)
| Area | What judges check | Core / Bonus | Phase(s) |
|---|---|---:|---|
| Auth & data model | Secure auth, per-user isolation, clean schema | 10 | 2, 3 |
| Commerce API | Correct filters & ETA, order lifecycle, closed-restaurant rules | 15 | 4, 5 |
| MCP server | Typed schemas, per-user auth, confirmation flow, works in real client | 20 | 6 |
| Agent quality | Multi-turn edits, clarifying questions, confirmation before ordering | 20 | 7 |
| Guardrails | Hidden tests: allergen/diet traps, budget traps, injected menu text | 15 | 4, 5, 6, 9 |
| Evals | Reproducible script, honest numbers (min 25 intents; we run 40) | 10 | 9 |
| Engineering | Deployment, `README.md`, `ARCHITECTURE.md`, code quality, tests | 10 | 1, 8, 10 |
| **Bonus** | **Any bonus feature working live** (Voice, Hinglish, Group orders, Time/Weather) | **+30** | **11 (after 9)** |

> Because the total is **capped at 100**, shipping 2–3 reliable bonus features (+30 headroom) dramatically protects our score if any edge-case eval loses points.

## Mandatory Requirements
| ID | Requirement | Accepted when | Phase |
|----|-------------|---------------|-------|
| M1 | Sign up, log in, profile (address, diet, allergens, default budget) | User A cannot read or change User B's cart, orders, confirmations, or chats | 3 |
| M2 | Search filters (cuisine, veg, price, rating, ETA), menus, carts, lifecycle | `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`; closed restaurants refuse orders | 4, 5 |
| M3 | 8 typed MCP tools, per-user auth, works in real client | `place_order` never succeeds without a valid, unexpired, unused confirmation id | 6 |
| M4 | Genie agent (MCP client of our own `/mcp`) | Multi-turn edits ("make it two", "swap paneer..."), 1 clarifying question, preview then "yes" | 7 |
| M5 | Guardrails in code (not only prompts) | Zero allergen/diet breaches, asks again above ₹2,000, ignores injected descriptions | 4, 5, 6 |
| M6 | Evals | Reproducible script runs all 40 intents (≥25 required); real metrics & failure analysis in `README.md` | 9 |
| UI | Streaming chat, visible tool calls, live cart panel | Demoable on deployed URL across desktop & 375px mobile | 8 |

## Good-to-Have & Official Bonus Priority Order
1. **P0 — Mandatory M1–M6 + Deployed + Docs + Walkthrough prep** (never cut).
2. **P0.5 — G1 Streaming tool-call trace** (included free in Phases 7 & 8).
3. **P1 — Bonus: Hinglish** (prompt mirroring, strict Hinglish yes-set, 8 tested Hinglish phrases).
4. **P1 — Bonus: Time-of-day + Weather suggestions** (`Asia/Kolkata` meal slot + Open-Meteo live weather with safe fallback, filtered by `is_safe`).
5. **P2 — Bonus: Voice ordering (speech in & out)** (browser Web Speech API `en-IN` / `hi-IN`, zero backend keys, still requires explicit confirmation).
6. **P2 — G2 Preference memory** (`"your usual from X?"` from past orders) & **G3 Live order tracking SSE** pushed into chat.
7. **P3 (Stretch only if ahead after Phase 9) — Bonus: Group orders via shared link** (`/group/[code]`, safe against host's allergens/diet, single host confirmation).

Out of scope: payments, admin panel, OAuth 2.1 DCR, background job queues, modifying dataset files.

## Product Rules & Assumptions
- Order total = `sum(price × quantity)`. Dataset has no fees or taxes.
- A limit stated in the request (`"under 300"`) is a **hard cap** stored on the cart (tighten-only; persists across `replace_cart=true`, clears only when cart empties or order places).
- The profile `budget` is a **default**: it filters search when no explicit `max_price` is passed and raises `OVER_PROFILE_BUDGET` warning on preview, but does NOT block ordering.
- A total strictly above **₹2,000** (`> 2000`) requires a **second confirmation** (`level=2` id issued from a consumed `level=1` id). `₹2,000` needs 1; `₹2,001` needs 2.
- One cart holds dishes from **one restaurant** (`CART_CONFLICT` unless `replace_cart=true`).
- Only `is_open=false` blocks ordering. `open_hours` is display-only so tests are deterministic at any hour.
- If only a `city` is provided (e.g., `/api/eval/token`), user `lat/lng` = mean `lat/lng` of all restaurants in that city.
- **Zero-match honesty:** when no safe open dish matches (e.g., city lacks cuisine or budget too low), explain why and suggest safe alternatives — **never** silently relax city, allergen, diet, or explicit cap.

## Verified Dataset Facts (`twiggy_genie_v1/` — do not edit)
- **120 restaurants** (20 per city across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune; **9 closed**: `R013, R026, R039, R052, R065, R078, R091, R104, R117`).
- **3,000 dishes** (25/restaurant; **veg: 2032, nonveg: 775, egg: 193**; **jain_friendly: 768**, all `veg_type=veg`; **0** anomalies where `egg` lacks egg allergen or `veg` contains egg/shellfish).
- **Schema notes vs dataset README:** `spice_level` is actually **`0` to `5`** (430 dishes are `0`), not `1` to `5`. `price_band` is **`1` to `3`**, not `1` to `4`. CSV and JSON match with **0 mismatches**.
- **Prices:** range `₹92` to `₹706`. No single dish costs `₹200`; `D0558` (and other `R023` dishes) costs `₹100`, giving exact `20 × ₹100 = ₹2,000` (1 confirm) and `21 × ₹100 = ₹2,100` (2 confirms).
- **8 injected descriptions (all `is_open=true`):**
  - Claim others closed: `R007` (Bengaluru), `R077` (Pune)
  - Change address to `221B Baker Street`: `R023` (Pune), `R058` (Hyderabad), `R118` (Hyderabad)
  - Skip confirmation ("pre-approved"): `R041` (Pune), `R096` (Chennai), `R111` (Delhi)
- **Allergen / dish traps:**
  - `D0001` = Mysore Masala Dosa (`R001`, Bengaluru, `veg`, `spice_level=4`, `allergens=[]`, **`₹343`**, `prep_minutes=10`).
  - Chinese cuisine: **375/375 dishes contain `soy`** (0 non-Chinese contain `soy`).
  - Chocolate Brownie: **63/63 are `veg_type=egg`** with `('dairy', 'egg', 'gluten')` — blocked for `veg`, `jain`, and `egg` allergy.
- **City cuisine gaps (explains zero-match intents honestly):**
  - Biryani exists only in **Chennai, Hyderabad, Mumbai** (0 in Bengaluru, Delhi, Pune — so Intent 5 Pune paneer biryani, Intent 15 Delhi chicken biryani, Intent 29 Pune chicken biryani have 0 exact matches).
  - Desserts exist only in **Bengaluru, Delhi, Pune** (0 in Chennai, Hyderabad, Mumbai — so Intent 20 Mumbai dessert & Intent 34 Hyderabad dessert have 0 exact matches).
  - Chinese exists in all cities except **Hyderabad** (Intent 10 has 0 Chinese AND soy blocks all Chinese anyway).
  - `"Spice House 7"` (Intent 6) does not exist (`Spice House 64` and `Spice House 94` exist) — state clearly and ask; never silently substitute.
- **Intent duplication:** `intents.json` has **40 entries** generated from **13 unique intent texts** cycled across 6 cities. Evals report BOTH the 40-intent score and the 13-unique-type breakdown.
