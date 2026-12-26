# Phases: 30-Hour Antigravity Execution Plan

Work: **25 h core + 2–3 h optional bonus (if ahead)**. Buffer, breaks, and sleep: **3–5 h**. `H` = hours since start.

| Phase | Name | Hours | Finish by | Rubric Area | Pts |
|-------|------|-------|-----------|-------------|----:|
| [01](phase-01.md) | Init, scaffold, and first live deploy | 1.5 | H1.5 | Engineering (infra) | — |
| [02](phase-02.md) | DB schema, seed (`twiggy_genie_v1/`), and ETA | 2.0 | H3.5 | Auth & data model | 10 |
| [03](phase-03.md) | Auth, profile, MCP tokens, `/api/eval/token` | 2.0 | H5.5 | Auth & data model | (incl.) |
| [04](phase-04.md) | Guardrails core, search, menu, cart | 3.0 | H8.5 | Commerce API + Guardrails | 15 + 15 |
| [05](phase-05.md) | Preview, atomic `place_order`, `>₹2,000`, simulator | 3.0 | H11.5 | Commerce API + Guardrails | (incl.) |
| [06](phase-06.md) | Remote MCP server (`mcp==2.4.1`) & real client | 2.5 | H14.0 | MCP server | 20 |
| [07](phase-07.md) | Genie agent loop, prompt, strict confirm, SSE | 3.5 | H17.5 | Agent quality | 20 |
| [08](phase-08.md) | Playwright template research, 3D visuals, Next.js UI | 3.0 | H20.5 | Engineering + UI/UX + G1 | 10 |
| [09](phase-09.md) | 40-intent evals, attack suite, failure fix | 2.0 | H22.5 | Evals + Guardrails | 10 |
| [11](phase-11-bonus.md) | *(Optional after Phase 9)* Bonus & Good-to-Have track | 1.5–2.5 | H25.0 | Bonus (capped at 100) | +30 |
| [10](phase-10.md) | Final deploy, `README.md`, secret scan, walkthrough | 2.0 | H27.0 | Engineering + 50% Walkthrough | (incl.) |

> Note: Run **Phase 11 (Bonus)** *between* Phase 9 and Phase 10 only if Phase 9 completes on schedule. Phase 10 always runs last so `README.md`, live deploy, and walkthrough reflect the final shipped system.

## Hard Checkpoints (Never Miss)
- **H14:** Redeploy immediately after Phase 6 so judges' 15 hidden `/mcp` tests can already pass end-to-end.
- **H18:** Behind schedule on UI? Ship a clean plain chat page + collapsible `ToolTrace` + `CartPanel` first; defer 3D polish.
- **H22.5:** Not finished with Phase 9? Drop Stretch Group Orders (and Voice/Weather if severely behind), keep Hinglish + Evals + Docs.
- **Never cut:** Guardrail tests, atomic confirmation tests, 40-intent eval script with honest numbers, live deployed URL, `README.md`, `ARCHITECTURE.md`, and AI walkthrough prep.

## How to Run Any Phase in Antigravity
Copy-paste this prompt (swap `NN`):

```text
Read AGENTS.md, ARCHITECTURE.md, and docs/phases/phase-NN.md.
Use update_steps to track the phase steps.
Implement only phase NN and write all tests listed in its Tests section.
Run the tests (plus guardrail-review if listed), report:
1) files changed, 2) exact test command + output, 3) open issues & walkthrough notes.
Then STOP before starting the next phase.
```
