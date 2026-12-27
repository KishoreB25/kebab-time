# Design Reference Notes (Playwright MCP Discovery)

Inspected via Playwright MCP on 2026-12-27 (open public pages only; no login/CAPTCHA bypassed, no assets copied).

## References Reviewed
1. **shadcn/ui Blocks** (`https://ui.shadcn.com/blocks`)
   - Clean split login composition (`login-04`: left form, right visual showcase panel) — adapted for `/login` with our warm-editorial palette + CSS 3D Genie Orb hero.
   - Compact bordered workspace chrome with crisp Desktop / Tablet / Mobile preview discipline and clear status indicators — adapted for `/` header profile chips + collapsible `ToolTrace` rows.
   - Highlighted AI Elements (`Trace`, `Code Block`) — informed our compact monospace JSON expanders inside `ToolTrace`.
2. **Aceternity UI — 3D Card Hover Tilt** (`https://ui.aceternity.com/components/3d-card-effect`)
   - Subtle pointer-driven `perspective` + `rotateX` / `rotateY` card tilt with soft specular sheen — adapted in `useTilt3D.ts` at a gentler `max 4deg` angle so food/confirmation cards feel tactile without motion sickness, disabled on touch devices and `prefers-reduced-motion: reduce`.

## Three Concrete Design Decisions for Twiggy Genie
1. **Hero & Empty State Identity:** Pure CSS 3D `GenieOrb3D` (layered radial sphere + orbiting spice ring + pointer parallax) with zero WebGL bundle bloat, keeping Next.js SSR instant and 375px mobile fast.
2. **Information Density in Chat:** `ToolTrace` rows start collapsed (`name` · `ok/blocked` badge · `ms`) so messages stay easy to scan while judges can click/Enter to inspect exact tool inputs & outputs.
3. **Mobile Ergonomics:** Below `768px`, the right-hand `CartPanel` + isometric `OrderTracker3D` collapse into a sticky `"Cart (n) • ₹total"` bottom bar opening an accessible slide-up sheet.
