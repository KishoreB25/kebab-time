# Phase 11 (Optional): Bonus (+30 pts) & Good-to-Have Track

- **Time:** 1.5–2.5 h *(Run ONLY after Phase 9 passes and before Phase 10!)*
- **Depends on:** Phase 09 (or Phase 08 for frontend modules)
- **Rubric:** Bonus **+30 pts** (Total capped at 100 — massive score insurance!) + Good-to-Have **G2** & **G3**
- **Type:** Optional (ship in priority order A → B → C → D → E; skip E if < 2.5 h left!)

> **Safety rule:** Every bonus feature feeds through the **exact same `app/services/guardrails.py` and confirmation flow**. Zero bonus code may bypass `is_safe`, `max_total`, `ConfirmationCard`, or `user_id` isolation.

## Priority Order of Bonus Modules

### 11A. Hinglish Ordering (Official Bonus — High ROI, Low Risk)
- **Files:** `backend/app/agent/prompt.py`, `backend/app/agent/confirm.py`, `evals/bonus_hinglish.json`
- **Behavior:**
  - Natural Hinglish comprehension & response mirroring (`"yaar kuch spicy bhejo 300 ke andar, peanut bilkul nahi"`, `"ek aur add kar do"`, `"paneer hata ke kuch halka daal do"`, `"haan kar do"`).
  - Strict Hinglish confirmation set already in `confirm.py` (`haan`, `ha`, `ha kar do`, `haan kar do`, `pakka`); rejects `"haan par naan bhi daal do"`.
- **Tests (`evals/run.py` + `tests/test_bonus_hinglish.py`):**
  - `8` Hinglish test phrases covering allergen filter, budget cap, multi-turn edit, ambiguous clarification, strict `"haan kar do"` vs `"haan par ek aur"`, and `> ₹2,000` double confirm.
  - Zero allergen/diet/budget violations.

### 11B. Time-of-Day + Live Weather Suggestions (Official Bonus — High ROI, Zero API Key)
- **Files:** `backend/app/services/suggestions.py`, `backend/app/api/extras.py`, `web/src/components/SuggestionBar.tsx`
- **Behavior:**
  - Determines meal slot from `Asia/Kolkata` clock: `breakfast` (06:00–11:00), `lunch` (11:00–16:00), `evening_snacks` (16:00–19:30), `dinner` (19:30–23:00), `late_night` (23:00–06:00).
  - Fetches current temperature & weather code for `city_center(profile.city)` from **Open-Meteo** (`https://api.open-meteo.com/v1/forecast?...`, `timeout=3s`, 10-min in-memory cache per city).
  - Maps weather (`rain`, `hot > 32°C`, `cool < 22°C`, `pleasant`) + meal slot to 3–4 contextual prompt chips & dish suggestions — **every suggested dish filtered via `is_safe()`**.
  - On Open-Meteo error/timeout or `WEATHER_ENABLED=false`, falls back cleanly to time-of-day only (`weather: null`).
- **Tests (`backend/tests/test_suggestions.py`):**
  - `test_ist_meal_slots`: tests all 5 time windows using injected `now`.
  - `test_weather_mock_rain_hot_and_timeout_fallback`: mocks `httpx` (no flaky network in CI!).
  - `test_suggestions_never_include_unsafe_dishes`: peanut/veg/jain user never gets unsafe suggestion dish.

### 11C. Voice Ordering — Speech In & Out (Official Bonus — High Demo Impact, Zero Backend Cost)
- **Files:** `web/src/components/VoiceButton.tsx`, `web/src/app/page.tsx`
- **Behavior:**
  - Uses browser **Web Speech API** (`SpeechRecognition` / `webkitSpeechRecognition`) with `en-IN` / `hi-IN` language toggle and optional `SpeechSynthesis` reply readout (mute toggle, auto-cancels on new message).
  - Voice transcript populates/submits through the **exact same chat pipeline** — voice **never** skips `ConfirmationCard` or auto-clicks Confirm.
  - Shows a polite tooltip/disabled state if the browser lacks Web Speech API support.
- **Tests (Playwright MCP + manual Chrome/Edge mic check):**
  - Verify graceful unsupported-browser fallback message, language toggle (`en-IN` ↔ `hi-IN`), TTS mute toggle persists, zero console errors.
  - Manual live test on Chrome: speak `"order something spicy under 300"` → transcript appears → Genie streams tools → stops at `ConfirmationCard`.

### 11D. Good-to-Have G2 (Preference Memory) & G3 (Live SSE Order Tracking)
- **Files:** `backend/app/services/usuals.py`, `backend/app/api/extras.py`, `web/src/components/OrderTracker3D.tsx`
- **G2 (`GET /api/me/usuals`):** queries top repeated past `order_items` for `user_id` ONLY, re-filters through current `is_safe()` and `is_open == True` (so if the user later adds a peanut allergy, their old peanut usual disappears!). Exposed as `"Your usual from X?"` chip & read-only prompt hint.
- **G3 (`GET /api/orders/{id}/stream`):** authenticated SSE endpoint pushing derived status ticks every `5s` until `DELIVERED` or `CANCELLED`; `OrderTracker3D` subscribes via `fetch` SSE and falls back to 5s polling on error.
- **Tests (`backend/tests/test_extras.py`):**
  - `test_usuals_isolated_by_user_and_refiltered_on_new_allergen`.
  - `test_order_stream_stops_at_terminal_state_and_blocks_other_user`.

### 11E. *(Stretch Only)* Group Orders via Shared Link (Official Bonus #4)
- **Gate:** Start **only** if Phases 1–9 + 11A–11C are done and ≥ 4 hours remain before deadline!
- **Files:** migration `0002_group_orders.py`, `backend/app/services/groups.py`, `backend/app/api/groups.py`, `web/src/app/group/[code]/page.tsx`
- **Security rules:**
  - Group locks to one restaurant + `strictest_diet` (jain > veg > eggetarian > nonveg) + `union_allergens` across host & participants (host starts with their profile).
  - Friends join via unguessable `code` (`/group/[code]`), enter display name, add items checked against `is_safe` using the **group's strictest diet & union allergens** + `is_open`.
  - Only the **authenticated host** can merge the group into their cart, run `preview_order`, and confirm (twice if `> ₹2,000`).
- **Tests (`backend/tests/test_groups.py`):**
  - `test_group_blocks_dish_violating_strictest_diet_or_union_allergen`.
  - `test_non_host_cannot_confirm_or_place_group_order`.
  - `test_group_above_2000_still_requires_two_confirmations`.

## Done When (Per Sub-Module Shipped)
- Each shipped sub-module has passing tests + `guardrail-review` pass (if backend touched).
- Only advertise **actually shipped & live-tested** bonus modules in `README.md` and `ARCHITECTURE.md`.
- Commit cleanly per sub-module (e.g., `feat(bonus): hinglish and weather suggestions`, `feat(bonus): voice input/output`, `feat(g2-g3): usuals and live sse tracking`).
