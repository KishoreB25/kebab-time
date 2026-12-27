# Design Reference Notes (ui_designs PDFs + Playwright MCP Discovery)

Inspected directly on 2026-12-27 (open public pages + attached `ui_designs/*.pdf`; no assets copied, no login/CAPTCHA bypassed).

## Food-Ordering PDFs (`ui_designs/`)
1. **Just Eat** (`www-just-eat-co-uk.pdf`)
   - Bold warm **burnt-orange/saffron hero gradient** (`#F36F00 → #D9480F → #A62B00`), clean display headline, rounded pill prompt/search bar with embedded CTA button, floating **right-side food bowl visual**.
   - **Espresso-dark (`#1B1410`) 3-step strip** directly below hero with crisp saffron line icons ("How to order" → adapted to "1. Set diet & allergies · 2. Chat or connect via MCP · 3. Preview & confirm safely").
2. **Uber Eats** (`www-ubereats-com-gb-...pdf`)
   - Geometric grotesque display typography (`Plus Jakarta Sans`), clean top bar (`Log in` + dark `Sign up` pills), **3-column feature cards**, and crisp **city directory grid** (adapted to Twiggy's 6 seeded cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
3. **Foodhub** (`foodhub-co-uk-...pdf`)
   - Floating **3D dish/ingredient chips** with green checkmarks orbiting a central menu-preview card, warm bold editorial accents, and clear trust badges.

## MCP Registry & Docs (Playwright MCP)
4. **Model Context Protocol Docs** (`modelcontextprotocol.io/docs/getting-started/intro`)
5. **Glama MCP Registry** (`glama.ai/mcp/servers`)
   - Clean monospace endpoint pills (`POST /mcp · Streamable HTTP`), tool-count chip (`8 typed tools`), copyable JSON client config card (`Cursor / Claude Desktop / Inspector`).

## Upgraded Visual Direction
- **Fonts:** `Plus Jakarta Sans` (expressive food-tech display headings) + `Inter` (clean UI body) + `JetBrains Mono` (MCP traces, IDs, `₹` prices).
- **Signed-out `/` Landing Hero:** Just Eat–style saffron/ember hero band + interactive prompt bar + **CSS 3D Layered Food Cloche & Orbiting Dish/MCP Diorama** + espresso-dark 3-step strip + interactive **3D Phone/MCP Preview** + 3-column audience cards + 6-city quick-start grid + copyable MCP config card.
- **Signed-in `/` Workspace:** Launches straight into the live Genie streaming chat + `ToolTrace` + `ConfirmationCard` + live `CartPanel`.
- **`/login`:** Cohesive warm-editorial split screen with espresso/saffron food hero panel matching the landing page!
