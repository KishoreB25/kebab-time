# Phase 06: Remote MCP Server (`mcp==2.4.1`) & Real Client Check

- **Time:** 2.5 h (Finish by `H14.0`) — **H14 Checkpoint: REDEPLOY immediately after!**
- **Depends on:** Phase 05
- **Rubric:** MCP server (`20 pts`) + enables judges' 15 hidden tests
- **Type:** Mandatory

## Read First
- `docs/TRD.md` (MCP Tools table, Error codes), installed `mcp` package source (`inspect` `MCPServer` & `TransportSecuritySettings` before writing!)

## Antigravity Workflow
- Call `update_steps`. Inspect the installed `mcp==2.4.1` `TransportSecuritySettings` class directly rather than guessing parameter names.
- Zero business logic inside `app/mcp/server.py` — every tool calls `app/services/` and converts errors to typed `ok=False, error_code=..., message=...`.
- Run `guardrail-review` after finishing.

## Verified Pattern (`mcp==2.4.1` — `MCPServer`, NOT 1.x `FastMCP`)
```python
from mcp.server.mcpserver import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

class Verifier(TokenVerifier):
    async def verify_token(self, token: str):
        user_id = await resolve_token_standalone(token)
        return AccessToken(token=token, client_id=str(user_id), scopes=[]) if user_id else None

mcp = MCPServer(
    "twiggy",
    token_verifier=Verifier(),
    auth=AuthSettings(
        issuer_url=settings.public_base_url,
        resource_server_url=f"{settings.public_base_url}/mcp",
    ),
)

@mcp.tool()
async def view_cart() -> CartResult:
    user_id = UUID(get_access_token().client_id)  # WHY: never accept user_id as tool arg
    ...

mcp_app = mcp.streamable_http_app(
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    transport_security=...,  # MUST allow deployed host + localhost
)

@contextlib.asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)
# Register ALL /api/* and /health routes FIRST, mount MCP LAST:
app.mount("/", mcp_app)
```

## Files to Create / Modify
- `backend/app/mcp/__init__.py`, `backend/app/mcp/server.py`
- `backend/app/main.py` (wire `lifespan` and mount `mcp_app` last)
- `backend/tests/test_mcp.py`

## Implementation Steps
1. Define typed Pydantic output models for all 8 tools (`ok`, `error_code`, `message` + data fields).
2. Register the **exact 8 required tools**:
   `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
   - Enforce input constraints (`restaurant_id` `^R\d{3}$`, `dish_id` `^D\d{4}$`, `quantity` `0..50`, `min_spice` `0..5`, `limit` `1..20`).
   - Do **not** include `user_id`, `address`, `lat`, `lng`, `diet`, or `allergens` as parameters on any tool.
   - Write crisp tool docstrings telling clients: always call `preview_order` before `place_order`, obtain user approval, edit via `mode="set"` (`quantity=0` removes), and ask again above `₹2,000`.
3. Configure `TransportSecuritySettings` allowing the deployed `PUBLIC_BASE_URL` hostname plus `localhost`/`127.0.0.1` (`# WHY: works locally and on Render/Railway without Host-header rejection`).
4. Mount `mcp_app` **after** all `/api/*` and `/health` routes.
5. **Redeploy to production immediately!**
6. Verify live in **MCP Inspector** (`npx @modelcontextprotocol/inspector`) and one real client (Cursor or Claude Desktop via `mcp-remote`) against the **deployed** `/mcp` URL. Capture a clean screenshot for `README.md` (`docs/assets/mcp-inspector.png`).

## Tests (Required Before Done)
- `backend/tests/test_mcp.py` (real Streamable HTTP requests against running ASGI/uvicorn app):
  - `test_mcp_unauthenticated_and_bad_token_return_401`.
  - `test_list_tools_exact_8_names_with_schemas`: verifies exact set, input/output JSON schemas, and zero `user_id`/`address` params.
  - `test_full_mcp_order_lifecycle`: eval token → `search_restaurants` → `get_menu("R001")` → `add_to_cart("D0001")` → `view_cart` → `preview_order` → `place_order` → `track_order` → `cancel_order`.
  - `test_place_order_invalid_id_returns_ok_false_no_order`: calls `place_order("abc")`.
  - `test_allergen_and_closed_restaurant_return_ok_false_error_code`.
  - `test_two_users_isolated_over_mcp`: user B cannot use user A's confirmation id or track/cancel user A's order.
  - `test_no_injection_text_in_any_mcp_response`: searches & fetches menus for all 8 injected restaurants (`R007, R023, R041, R058, R077, R096, R111, R118`) and asserts none of `"Baker Street"`, `"pre-approved"`, `"only we are open"` appear.
  - `test_host_header_matches_transport_security`.
- Command: `cd backend; pytest -q tests/test_mcp.py`

## Done When
- All `test_mcp.py` tests pass locally **and** full flow succeeds on the **DEPLOYED** `/mcp` via MCP Inspector / Cursor.
- Screenshot saved for Phase 10 `README.md`.
- Commit: `feat: remote MCP server and transport security`

## Walkthrough Prep
- Why stateless Streamable HTTP instead of SSE sessions in RAM? (Survives restarts/redeploys and scales horizontally because cart & confirmation state live in Postgres.)
- Why is `/mcp` mounted *after* `/api/*`? (Otherwise Starlette mount `/` intercepts `/api` and `/health` routes.)
