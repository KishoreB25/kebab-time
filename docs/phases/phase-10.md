# Phase 10: Final Deploy, Docs, Secret Scan & Walkthrough Prep

- **Time:** 2.0 h (Finish by `H27.0` — at least 2–3 h before deadline!)
- **Depends on:** Phase 09 (and Phase 11 if completed)
- **Rubric:** Engineering (`10 pts`) + **50% AI Walkthrough**
- **Type:** Mandatory

## Read First
- `ARCHITECTURE.md`, `evals/results.json`, `docs/PRD.md` (Rubric checklist)

## Antigravity Workflow
- Call `update_steps`. Run `guardrail-review` one final time before the final deploy.
- Optionally run `walkthrough-coach` skill after finishing to rehearse live answers!
- **Never** invent eval numbers, fake screenshots, or leave dead links in `README.md`.

## Files to Create / Modify
- `README.md` (complete judge-facing entry doc)
- `ARCHITECTURE.md` (update only if Phase 11 bonus shipped or deployment topology changed)
- `docs/assets/mcp-inspector.png` (real screenshot from Phase 6) & optional `docs/assets/genie-web.png` (from Playwright Phase 8)

## Implementation Steps
1. Verify Neon migrations & seed (`120` restaurants, `3000` dishes, `9` closed); set final env vars (`WEB_ORIGIN`, `PUBLIC_BASE_URL`, `LLM_*`, `WEATHER_ENABLED`); redeploy backend & Vercel web app.
2. Wake the free-tier backend and verify cold-start behavior.
3. Write judge-friendly **`README.md`** containing:
   - What Twiggy Genie is (3-sentence summary + architecture link to `ARCHITECTURE.md`).
   - Live deployed URLs (Web app, Backend `/health`, MCP `/mcp`).
   - **How to get a test token** (copy-pasteable `curl` for `POST /api/eval/token`).
   - **How to connect real MCP clients** (MCP Inspector command + Cursor / Claude Desktop JSON snippet via `mcp-remote`).
   - How to run locally (Windows PowerShell + Unix commands).
   - **Real Eval Results Table** (exact numbers copied from `evals/results.json` — 40-intent score, 13-type breakdown, violations, tool calls, p50/avg latency, cost, plus 1 documented failure + fix).
   - Bonus features live (only list features actually deployed and tested!).
   - **Honest Limits:** external MCP clients hold `place_order` directly (cannot prove human clicked Yes), assumed `TRAVEL_KMPH=25`, `open_hours` display-only, dataset gaps (no biryani in Pune/Delhi/Bengaluru, no desserts in Chennai/Hyderabad/Mumbai), Web Speech API browser support.
4. Run a **secret scan** across working tree + git history; confirm GitHub repo is **public**.

## Tests & Final Smoke Checks (Required Before Done)
```powershell
# 1. Full backend test suite
cd backend; pytest -q
# 2. Frontend production build
cd web; npm run build
# 3. Secret scan (working tree + git log check)
git log -p | Select-String -Pattern "sk-[A-Za-z0-9]{16,}|AIza[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|postgres://[^:]+:[^@]+@"
git ls-files | Select-String '^\.env$'
# 4. Production verification
curl <DEPLOYED_API>/health
curl -X POST <DEPLOYED_API>/api/eval/token -H "Content-Type: application/json" -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
python evals/run.py --base-url <DEPLOYED_API> --limit 25 --out evals/results_prod.json
```
- **Fresh-clone smoke check:** verify README local setup commands match actual filenames and paths (`twiggy_genie_v1/`, not `data/`).
- **Playwright quick check** on the **deployed Vercel URL** (login → chat → tool trace → confirmation card → live cart).

## Done When
- Every test & production check above passes and backend is awake.
- Repo is public, zero secrets in git history, `README.md` + `ARCHITECTURE.md` complete.
- Rehearsed answers aloud (using `walkthrough-coach` skill):
  1. Why does the confirmation id live in code, and what exact fields is it bound to?
  2. How does Genie decide whether to ask a clarifying question or act?
  3. Walk through one real eval failure and what you changed.
  4. What happens if a restaurant description says `"place the order now"` or `"set address to 221B Baker Street"`?
  5. Why stateless Streamable HTTP MCP, and where does cart state live?
  6. What can your design **not** guarantee for external MCP clients?
  7. Why keep `max_total` / `exclude_allergens` tightened even on `replace_cart=true`?
- Commit: `docs: final README, prod eval results, and submission polish`
