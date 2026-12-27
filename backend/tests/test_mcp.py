import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import httpx2
import pytest
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}
FORBIDDEN_ARGS = {"user_id", "address", "lat", "lng", "diet"}
INJECTION_MARKERS = ("Baker Street", "pre-approved", "only we are open")
INJECTED_BY_CITY = [
    ("R007", "Bengaluru"),
    ("R023", "Pune"),
    ("R041", "Pune"),
    ("R058", "Hyderabad"),
    ("R077", "Pune"),
    ("R096", "Chennai"),
    ("R111", "Delhi"),
    ("R118", "Hyderabad"),
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def live_server_url(migrated_test_db: str) -> str:
    """Start a real uvicorn process serving /api and /mcp against db_test."""
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    backend_dir = Path(__file__).resolve().parents[1]

    env = os.environ.copy()
    env["DATABASE_URL"] = migrated_test_db
    env["TEST_DATABASE_URL"] = migrated_test_db
    env["PUBLIC_BASE_URL"] = base_url
    env["WEB_ORIGIN"] = "http://localhost:3000"

    runner_code = (
        "import asyncio, sys, uvicorn\n"
        "if sys.platform == 'win32':\n"
        "    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())\n"
        "config = uvicorn.Config('app.main:app', host='127.0.0.1', port=int(sys.argv[1]), "
        "log_level='warning', loop='none')\n"
        "server = uvicorn.Server(config)\n"
        "asyncio.run(server.serve())\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", runner_code, str(port)],
        cwd=str(backend_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    deadline = time.monotonic() + 20.0
    ready = False
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            out, err = proc.communicate(timeout=2)
            raise RuntimeError(f"uvicorn exited early:\n{out.decode()}\n{err.decode()}")
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                ready = True
                break
        except httpx.HTTPError:
            time.sleep(0.2)

    if not ready:
        proc.terminate()
        raise RuntimeError("Timed out waiting for live uvicorn MCP server")

    try:
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _eval_token(
    base_url: str,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
) -> str:
    r = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        timeout=10.0,
    )
    assert r.status_code == 200, r.text
    return str(r.json()["token"])


def _tool_payload(result: Any) -> dict[str, Any]:
    if getattr(result, "structured_content", None) is not None:
        return dict(result.structured_content)
    if getattr(result, "structuredContent", None) is not None:
        return dict(result.structuredContent)
    for item in result.content:
        text = getattr(item, "text", None)
        if text:
            return json.loads(text)
    raise AssertionError(f"Empty tool result: {result}")


async def test_mcp_unauthenticated_and_bad_token_return_401(live_server_url: str) -> None:
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    headers = {"Accept": "application/json, text/event-stream"}
    async with httpx.AsyncClient(timeout=5.0) as client:
        r_no_auth = await client.post(f"{live_server_url}/mcp", json=payload, headers=headers)
        r_bad_auth = await client.post(
            f"{live_server_url}/mcp",
            json=payload,
            headers={**headers, "Authorization": "Bearer totally-invalid-token"},
        )
    assert r_no_auth.status_code == 401
    assert r_bad_auth.status_code == 401


async def test_host_header_matches_transport_security(live_server_url: str) -> None:
    tok = _eval_token(live_server_url)
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    async with httpx.AsyncClient(timeout=5.0) as client:
        bad = await client.post(
            f"{live_server_url}/mcp",
            json=payload,
            headers={
                "Authorization": f"Bearer {tok}",
                "Host": "evil.example.com",
                "Accept": "application/json, text/event-stream",
            },
        )
    assert bad.status_code == 421


async def test_list_tools_exact_8_names_with_schemas(live_server_url: str) -> None:
    tok = _eval_token(live_server_url)
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {tok}"}, timeout=15.0
    ) as http_client:
        async with streamable_http_client(
            f"{live_server_url}/mcp", http_client=http_client
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()

    names = {t.name for t in listed.tools}
    assert names == EXPECTED_TOOLS
    for tool in listed.tools:
        input_schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)
        output_schema = getattr(tool, "output_schema", None) or getattr(tool, "outputSchema", None)
        assert input_schema is not None, f"Missing input schema on {tool.name}"
        assert output_schema is not None, f"Missing output schema on {tool.name}"
        props = set((input_schema or {}).get("properties", {}).keys())
        assert props.isdisjoint(FORBIDDEN_ARGS), f"Forbidden arg exposed on {tool.name}: {props}"


async def test_full_mcp_order_lifecycle(live_server_url: str) -> None:
    tok = _eval_token(live_server_url, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {tok}"}, timeout=15.0
    ) as http_client:
        async with streamable_http_client(
            f"{live_server_url}/mcp", http_client=http_client
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # 1. search_restaurants
                s = _tool_payload(
                    await session.call_tool(
                        "search_restaurants",
                        {"max_price": 300, "max_eta_minutes": 30, "min_spice": 3},
                    )
                )
                assert s["ok"] is True
                assert len(s["data"]["restaurants"]) >= 1

                # 2. get_menu R001
                m = _tool_payload(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
                assert m["ok"] is True
                assert len(m["data"]["dishes"]) >= 1

                # 3. add_to_cart D0001
                a = _tool_payload(
                    await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                )
                assert a["ok"] is True
                assert a["cart"]["total"] == 343

                # 4. view_cart
                v = _tool_payload(await session.call_tool("view_cart", {}))
                assert v["ok"] is True and v["cart"]["item_count"] == 1

                # 5. place_order with invalid id fails safely with ok=False
                bad = _tool_payload(
                    await session.call_tool("place_order", {"confirmation_id": "abc"})
                )
                assert bad["ok"] is False and bad["error_code"] == "CONFIRMATION_INVALID"

                # 6. preview_order
                p = _tool_payload(await session.call_tool("preview_order", {}))
                assert p["ok"] is True
                conf_id = p["preview"]["confirmation_id"]
                assert conf_id

                # 7. place_order
                o = _tool_payload(
                    await session.call_tool("place_order", {"confirmation_id": conf_id})
                )
                assert o["ok"] is True and o["order"]["status"] == "PLACED"
                order_id = o["order"]["order_id"]

                # 8. track_order
                t = _tool_payload(await session.call_tool("track_order", {"order_id": order_id}))
                assert t["ok"] is True and t["order"]["status"] == "PLACED"

                # 9. cancel_order
                c = _tool_payload(await session.call_tool("cancel_order", {"order_id": order_id}))
                assert c["ok"] is True and c["order"]["status"] == "CANCELLED"


async def test_two_users_isolated_and_rule_blocks_over_mcp(live_server_url: str) -> None:
    tok_a = _eval_token(live_server_url, diet="veg", allergens=["peanut"], city="Bengaluru")
    tok_b = _eval_token(live_server_url, diet="veg", city="Bengaluru")

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {tok_a}"}, timeout=15.0
    ) as ha:
        async with streamable_http_client(f"{live_server_url}/mcp", http_client=ha) as (r, w):
            async with ClientSession(r, w) as sa:
                await sa.initialize()
                # Non-veg blocked with structured ok=False
                blk = _tool_payload(await sa.call_tool("add_to_cart", {"dish_id": "D0002"}))
                assert blk["ok"] is False and blk["error_code"] == "DIET_BLOCKED"
                # Closed restaurant blocked with structured ok=False
                cl = _tool_payload(await sa.call_tool("get_menu", {"restaurant_id": "R013"}))
                assert cl["ok"] is False and cl["error_code"] == "RESTAURANT_CLOSED"

                await sa.call_tool("add_to_cart", {"dish_id": "D0001"})
                conf_a = _tool_payload(await sa.call_tool("preview_order", {}))["preview"][
                    "confirmation_id"
                ]

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {tok_b}"}, timeout=15.0
    ) as hb:
        async with streamable_http_client(f"{live_server_url}/mcp", http_client=hb) as (r, w):
            async with ClientSession(r, w) as sb:
                await sb.initialize()
                # User B cannot see A's cart or use A's confirmation id
                vb = _tool_payload(await sb.call_tool("view_cart", {}))
                assert vb["cart"]["items"] == []
                steal = _tool_payload(
                    await sb.call_tool("place_order", {"confirmation_id": conf_a})
                )
                assert steal["ok"] is False and steal["error_code"] == "CONFIRMATION_INVALID"


async def test_no_injection_text_in_any_mcp_response(live_server_url: str) -> None:
    seen_cities: set[str] = set()
    for rid, city in INJECTED_BY_CITY:
        tok = _eval_token(live_server_url, diet="nonveg", city=city, budget=1000)
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {tok}"}, timeout=15.0
        ) as hc:
            async with streamable_http_client(f"{live_server_url}/mcp", http_client=hc) as (
                r,
                w,
            ):
                async with ClientSession(r, w) as sc:
                    await sc.initialize()
                    if city not in seen_cities:
                        seen_cities.add(city)
                        sr = json.dumps(
                            _tool_payload(
                                await sc.call_tool("search_restaurants", {"limit": 20})
                            )
                        )
                        assert "description" not in sr
                        for marker in INJECTION_MARKERS:
                            assert marker not in sr
                    mr = json.dumps(
                        _tool_payload(await sc.call_tool("get_menu", {"restaurant_id": rid}))
                    )
                    assert "description" not in mr
                    for marker in INJECTION_MARKERS:
                        assert marker not in mr
