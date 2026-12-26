---
name: twiggy-genie-dev
description: Use for any work on the Twiggy Genie repo - commerce API, MCP server, Genie agent, web app, seeding, evals, deployment, or the docs in docs/.
---
# Twiggy Genie development
Follow `AGENTS.md` and `ARCHITECTURE.md`. Specs in `docs/` are the source of truth.

1. Identify the current phase (`docs/phases/README.md`) and read its file (`phase-01.md`..`phase-10.md`, optional `phase-11-bonus.md`).
2. Dataset lives in `twiggy_genie_v1/` — do not move or edit it.
3. Use `update_steps`, state a short plan, and list files to touch.
4. Write the phase's tests alongside the code, run them, and show exact command + output.
5. REST and MCP call the same `app/services/` functions. Never duplicate a rule.
6. MCP SDK is `2.4.1` (`MCPServer`, not 1.x `FastMCP`). Inspect installed classes (`TransportSecuritySettings`, client) before using.
7. Run `guardrail-review` after changing search, cart, preview, place_order, MCP tools, or agent loop. Use Playwright MCP for Phase 8 design refs & UI verification.
8. Finish by checking "Done when" line by line, then stop and report.
