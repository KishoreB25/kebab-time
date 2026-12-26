# UI/UX: Twiggy Genie Web App

Warm editorial Indian food-tech aesthetic paired with **tasteful, lightweight 3D visuals**, transparent AI tool traces, and zero-friction confirmation UX.

## Phase 8 Step 0 — Playwright Design Template Discovery
Before building UI components, use the **Playwright MCP server** (`browser_navigate`, `browser_snapshot`, `browser_take_screenshot`, `browser_resize`) to inspect open public design references:
1. Search modern food-ordering, AI assistant chat, and 3D bento-card templates (e.g., shadcn/ui blocks, open Aceternity/Magic UI previews, Tailwind UI public previews, Dribbble/Awwwards public shots, Three.js lightweight hero demos).
   - If any page is gated by login/CAPTCHA/anti-bot, **skip immediately** and pick an open alternative.
2. Save **original layout notes, palette notes, and motion ideas** (not copyrighted images/assets) in `docs/design-refs/notes.md` (screenshots optional, gitignored if large).
3. Extract 3 concrete decisions to keep Genie crisp & distinctive: hero composition, chat + tool-trace density, and mobile bottom-sheet ergonomics.

## Screens
1. **`/login`**: Split layout — left: sign up / log in form; right: interactive **3D Genie Food Orb & Orbiting Spice Ring** hero with subtle mouse parallax and value props ("MCP-powered • Allergen-safe • Double-checked > ₹2,000").
2. **`/onboarding` & `/profile`**: City selector, delivery address, diet (radio cards), allergens (toggle chips with icons + text, never colour alone), default budget, **"Create MCP Token"** (copy once + prefix list + revoke button), quick Claude Desktop / Cursor / MCP Inspector config snippet.
3. **`/` (Genie Chat)**:
   ```text
   +------------------------------------------+------------------------+
   | header: Twiggy Genie [3D mini-orb]       | Profile chips          |
   | [veg] [No peanut] [Bengaluru] [₹500]     | [Mic] [TTS] [Orders]   |
   +------------------------------------------+------------------------+
   | messages (streaming, markdown + cards)   | Cart (live SSE sync)   |
   |  [Empty state: 3D Cloche + Time/Weather  |  Restaurant + ETA      |
   |   suggestion chips + "Your Usual" chip]  |  Items × qty           |
   |  ▸ tool: search_restaurants  ok  142ms   |  Total / hard cap      |
   |  [BlockedNotice w/ safe alternative]     |  Pending confirm alert |
   |  [ConfirmationCard w/ countdown]         |                        |
   |                                          | Live Order Tracker     |
   | [ 3D-tilting Input ............ ] [Mic][>] | (isometric 5-step bar) |
   +------------------------------------------+------------------------+
   ```
   Below `768px`: Cart & Live Order Tracker collapse into a sticky bottom bar `"Cart (n) • ₹total"` opening a smooth bottom sheet.
4. **`/group/[code]`** *(Stretch bonus — Phase 11 only)*: Shareable link where friends enter their name and add safe dishes filtered by the group's union allergens/strictest diet.

## 3D Visuals Plan (Fast, Accessible, Respects `prefers-reduced-motion`)
| Surface | Visual | Implementation |
|---|---|---|
| `/login` hero | Floating stylized food cloche / spice orb with orbiting dish badges & warm glow responding to pointer parallax | **Default:** pure CSS 3D `perspective` + layered SVG + pointer CSS variables (0 extra deps, instant SSR). **Optional upgrade (ask user first):** lazy-loaded `three` + `@react-three/fiber` (`next/dynamic(..., { ssr: false })`) |
| Empty chat `/` | Compact animated **3D Genie Orb** with state modes (`idle`, `thinking/streaming`, `blocked`, `confirmed`) — always paired with a text status label | Lightweight CSS 3D conic sphere + GPU keyframes |
| Dish / Confirmation / Suggestion cards | Subtle tactile **3D perspective tilt** (`max 4deg rotateX/Y`) + soft warm specular sheen on hover | Small React hook (`useTilt3D`), disabled on touch & reduced motion |
| Live Order Tracker | Isometric 3D-styled delivery route path (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`) with moving rider pin & ETA pulse | Pure SVG + CSS 3D perspective + SSE updates |

Guardrails for 3D:
- Never block initial paint, SSE streaming, or form submission.
- Zero horizontal overflow at `375px` width.
- Honor `@media (prefers-reduced-motion: reduce)` by disabling spins/parallax automatically.

## Core Components
- **`ToolTrace`**: Collapsed row per MCP call (`tool_name`, `ok` / `blocked` badge, duration in ms); click/Enter expands formatted JSON input & output.
- **`ConfirmationCard`**: Items, total, ETA, delivery address, warnings (`OVER_PROFILE_BUDGET`, `LARGE_ORDER`), live expiry countdown, `Confirm order` & `Change` buttons. Above `₹2,000` renders an explicit amber/danger second card: `"Large order (> ₹2,000) — please confirm again"`.
- **`CartPanel`**: Updated automatically from every SSE `cart` event; shows restaurant, ETA, items, active hard caps (`Max ₹300`, `No peanut`), and order status. Read-only in v1; edits happen naturally in chat (keeps LLM/cart single-source).
- **`BlockedNotice`**: Explicit icon + rule name (`"Blocked: contains peanut"`) + one-click safe alternative prompt chip.
- **`SuggestionBar`**: Time-of-day (`Asia/Kolkata`) + weather-aware chips from `GET /api/suggestions` (plus G2 `"Your usual"` chip when past orders exist).
- **`VoiceControls`** *(Phase 11 bonus)*: Mic button (`en-IN` / `hi-IN` Web Speech API) + optional TTS mute toggle. Transcript enters the chat box; **never** auto-confirms an order.

## Design Tokens
- Background `#FFFBF5`, elevated surface `#FFFFFF`, border `#EFE6DA`
- Text `#1F1A17`, muted text `#6E6259`
- Primary `#E8590C` (saffron-ember), warm accent `#F59F00` (turmeric)
- Success `#2B8A3E`, warning `#D9480F`, danger `#C92A2A`
- Radius `12px` (cards) / `18px` (chat shell) / `999px` (chips)
- Fonts: `Inter` or `Plus Jakarta Sans` (UI) + `JetBrains Mono` (tool traces, confirmation IDs, ₹ amounts) via `next/font/google`.

## Required States & Accessibility
- Empty chat, streaming typing indicator, LLM/network error with `Retry`, expired confirmation (button disabled + `"Preview again"`), empty cart, signed out redirect, mic unsupported fallback, reduced-motion mode.
- Full keyboard navigation (tab order, visible focus rings, Enter to send/confirm/expand tool trace).
- Status is **never** communicated by colour alone (always icon + text label).

## Playwright Verification Checklist (End of Phase 8)
- Screenshots & DOM checks at `1440×900`, `768×1024`, `375×812`.
- Zero console errors, zero 4xx/5xx on happy path, zero horizontal overflow.
- Real SSE stream, collapsible `ToolTrace`, `ConfirmationCard` countdown & disabled expired state, mobile bottom sheet open/close, keyboard focus check.
