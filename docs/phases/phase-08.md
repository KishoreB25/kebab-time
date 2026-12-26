# Phase 08: Playwright Design Research, 3D Visuals & Next.js Web App

- **Time:** 3.0 h (Finish by `H20.5`) — **H18 fallback:** ship clean chat + trace + cart first if behind!
- **Depends on:** Phase 07
- **Rubric:** Engineering (`10 pts` shared) + UI/UX mandatory + G1 Streaming tool trace
- **Type:** Mandatory

## Read First
- `docs/UI_UX.md`, `docs/TRD.md` (SSE events & REST endpoints)

## Antigravity Workflow
- Call `update_steps`. Start with **Playwright MCP design-template discovery** before writing CSS/components.
- Finish with **Playwright MCP live visual & E2E verification** across desktop (`1440×900`), tablet (`768×1024`), and mobile (`375×812`).
- **Dependency rule:** Default 3D visuals use zero-dependency CSS 3D `perspective` + SVG + pointer parallax. If you want full WebGL (`three` / `@react-three/fiber`), **ask the user first** and lazy-load via `next/dynamic(..., { ssr: false })`.

## Files to Create / Modify
- `docs/design-refs/notes.md` *(original layout, palette, and 3D motion notes from Playwright research)*
- `web/src/app/layout.tsx`, `web/src/app/globals.css` (design tokens, fonts, `prefers-reduced-motion` rules)
- `web/src/lib/api.ts` (typed REST client + `fetch` SSE stream parser — **not** `EventSource`)
- `web/src/hooks/useTilt3D.ts` (subtle GPU-composited hover tilt, disabled on touch & reduced motion)
- `web/src/components/GenieOrb3D.tsx` (CSS 3D orb/cloche for `/login` hero & chat welcome/thinking states)
- `web/src/components/ToolTrace.tsx` (collapsible row: name, ok/blocked badge, ms duration, expanded JSON)
- `web/src/components/ConfirmationCard.tsx` (items, total, ETA, address, warnings, live countdown, Confirm/Change, level-2 large-order banner)
- `web/src/components/CartPanel.tsx` (live from `cart` SSE events, hard-cap chips, mobile bottom sheet)
- `web/src/components/BlockedNotice.tsx` (rule icon + reason + one-click safe alternative)
- `web/src/components/OrderTracker3D.tsx` (isometric 5-step delivery tracker; polls 5s, upgraded to SSE in Phase 11)
- `web/src/app/login/page.tsx`, `web/src/app/onboarding/page.tsx`, `web/src/app/profile/page.tsx`, `web/src/app/page.tsx`

## Implementation Steps
1. **Playwright Design-Template Search (Step 0):**
   - Use Playwright MCP (`browser_navigate`, `browser_snapshot`, `browser_take_screenshot`, `browser_resize`) to browse open public template galleries (e.g., shadcn/ui blocks, Aceternity/Magic UI component previews, Dribbble/Awwwards public shots, Three.js showcase demos). Skip any site gated by login/CAPTCHA/anti-bot.
   - Record concrete inspiration notes (layout hierarchy, card spacing, warm palette contrast, 3D hover subtlety, mobile bottom-sheet pattern) in `docs/design-refs/notes.md`. Do NOT copy copyrighted assets.
2. **Design System & 3D Primitives:**
   - Implement warm-editorial tokens from `docs/UI_UX.md` (`#FFFBF5`, `#E8590C`, `#2B8A3E`, `#C92A2A`), `Plus Jakarta Sans`/`Inter` + `JetBrains Mono`.
   - Build `GenieOrb3D` (idle / thinking / blocked / confirmed states — always paired with text label!) and `useTilt3D` (`max 4deg`, GPU-only).
   - Build `OrderTracker3D` isometric 5-step path (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
3. **Auth, Onboarding & MCP Token Page:**
   - `/login` split layout with 3D hero orb; `/onboarding` & `/profile` with diet radio cards, allergen chips (icon + label), city/address, budget, **"Create MCP Token"** (copy-once modal + prefix list + revoke button) + copyable Cursor/Claude Desktop JSON config snippet.
4. **Streaming Chat Workspace (`/`):**
   - `fetch` POST `/api/chat` SSE reader parsing `token`, `tool_call`, `tool_result`, `cart`, `confirmation`, `order`, `error`, `done`.
   - Collapsible `ToolTrace`, `BlockedNotice`, `ConfirmationCard` (live expiry countdown; disables button on expiry with `"Preview again"`; amber double-confirm card for `> ₹2,000`), `CartPanel` synced on every `cart` event.
   - Responsive mobile bottom sheet below `768px` (`"Cart (n) • ₹total"`).
   - States: empty chat, streaming dots, LLM error + `Retry`, expired card, empty cart, signed-out redirect.
5. Configure `WEB_ORIGIN` (backend) and `NEXT_PUBLIC_API_BASE_URL` (Vercel), redeploy both.

## Tests & Verification (Required Before Done)
- Build check:
  ```powershell
  cd web; npm run build
  ```
- **Playwright MCP E2E & Visual Audit** (against local running stack, then spot-check deployed URL):
  - `test_login_signup_profile_mcp_token`: sign up, set `veg` + `peanut` allergen + `Bengaluru`, create MCP token, verify raw token shown once and copy button present.
  - `test_chat_stream_tool_trace_confirm_track`: order spicy veg dish under ₹300 → verify streaming tokens, expand `ToolTrace`, see `CartPanel` update, click Confirm, verify `OrderTracker3D` transitions.
  - `test_large_order_double_confirm`: order > ₹2,000 → verify second `"Large order (> ₹2,000)"` card appears before placing.
  - `test_reload_persists_cart_and_history`.
  - `test_responsive_and_cleanliness`: inspect `1440×900`, `768×1024`, and `375×812` screenshots — zero horizontal overflow, mobile bottom sheet opens cleanly, zero console errors, zero unexpected 4xx/5xx network responses, keyboard Tab/Enter reachable.
  - `test_reduced_motion`: confirm animations/parallax pause under `prefers-reduced-motion: reduce`.

## Done When
- `npm run build` exits 0 with zero TypeScript/lint errors.
- Playwright checks pass across desktop, tablet, and 375px mobile on the deployed site.
- Commit: `feat: genie web app with 3d visuals and playwright audit`

## Walkthrough Prep
- Why use `fetch` + ReadableStream instead of native `EventSource` for `/api/chat`? (`EventSource` only supports `GET` and cannot attach custom `Authorization` bearer headers cleanly.)
- How do our 3D visuals stay fast and accessible? (GPU-composited CSS 3D by default, zero SSR blocker, `prefers-reduced-motion` honored, status always shown with text + icon.)
