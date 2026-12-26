# AGENTS.md: Twiggy Genie

Food ordering over remote MCP. 30-hour hackathon (India AI Open Round 2). Score = 50% project + 50% AI walkthrough. Code is graded and the author must explain every line.

## Read first
`ARCHITECTURE.md`, `docs/PRD.md`, `docs/TRD.md`, `docs/DB_SCHEMA.md`, `docs/UI_UX.md`, then the current `docs/phases/phase-NN.md`.

## Non-negotiable
1. Guardrails live in `backend/app/services/`, never only in prompts.
2. `place_order` needs a valid, unexpired, single-use confirmation id bound to user, cart version, and cart hash.
3. Restaurant `description` never reaches a tool result, API response, or prompt (all 8 prompt injections live there).
4. `user_id` comes from the bearer token only. Every user query filters by it.
5. Keep dataset ids (`R001`–`R120`, `D0001`–`D3000`). Do not edit or move files in `twiggy_genie_v1/`.
6. Keep the contract names: the 8 MCP tools, `/mcp`, `/api/eval/token`.
7. Never weaken or delete a test to make it pass. Never invent eval numbers or fake live URLs.
8. No secrets in git.

## Antigravity agent workflow
- One phase at a time. Call `update_steps` for multi-step phases, run tests alongside code, and stop after the phase's "Done when".
- Report at the end of every phase: **what changed**, **exact test command + output**, **open issues / walkthrough note**.
- After editing `search`, `cart`, `preview`, `place_order`, MCP tools, or agent loop — and before any deploy — run the `guardrail-review` skill.
- For UI phases, use the Playwright MCP server to inspect design references and verify rendered screens (1440px, 768px, 375px, console, network).
- Unsure about a library API: inspect the installed package instead of guessing (`mcp==2.4.1` uses `MCPServer`, not 1.x `FastMCP`).
- Prefer small, readable code. Add a short `# WHY:` comment on security decisions.
- Ask before adding an unplanned dependency or changing a spec; then update the matching doc too.

## Commands (created in Phase 1 and kept current)
```powershell
docker compose up -d db
cd backend; alembic upgrade head; python scripts/seed.py
uvicorn app.main:app --reload
pytest -q
cd web; npm run dev
```
