"""Custom readable Genie agent loop acting as an MCP client of our own /mcp server."""

import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.confirm import is_explicit_yes
from app.agent.llm import LLMClientProtocol, OpenAICompatibleLLMClient
from app.agent.prompt import build_system_prompt
from app.models import Cart, ChatMessage, Confirmation, Profile
from app.services.cart import build_cart_view

MAX_TOOL_CALLS_PER_TURN = 8
# WHY: The Genie LLM must NEVER be able to place orders directly — only human click or strict 'yes'.
FORBIDDEN_LLM_TOOLS: frozenset[str] = frozenset({"place_order"})


class ToolExecutorProtocol(Protocol):
    async def list_tools_for_llm(self) -> list[dict[str, Any]]: ...
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


def _extract_tool_payload(result: Any) -> dict[str, Any]:
    if getattr(result, "structured_content", None) is not None:
        return dict(result.structured_content)
    if getattr(result, "structuredContent", None) is not None:
        return dict(result.structuredContent)
    for item in getattr(result, "content", ()):
        text = getattr(item, "text", None)
        if text:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"ok": False, "error_code": "INVALID_TOOL_RESPONSE", "message": text}
    return {"ok": False, "error_code": "EMPTY_TOOL_RESPONSE", "message": "Empty tool response"}


def _to_openai_tool(tool: Any) -> dict[str, Any]:
    schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {
        "type": "object",
        "properties": {},
    }
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": getattr(tool, "description", None) or "",
            "parameters": schema,
        },
    }


@asynccontextmanager
async def open_mcp_executor(mcp_url: str, bearer_token: str) -> AsyncIterator["MCPToolExecutor"]:
    """Open one authenticated mcp==2.4.1 Streamable HTTP client session for the entire turn."""
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {bearer_token}"},
        timeout=25.0,
    ) as http_client:
        # mcp==2.4.1 streamable_http_client yields exactly 2 streams: (read, write).
        async with streamable_http_client(mcp_url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield MCPToolExecutor(session)


class MCPToolExecutor:
    def __init__(self, session: ClientSession) -> None:
        self._session = session

    async def list_tools_for_llm(self) -> list[dict[str, Any]]:
        listed = await self._session.list_tools()
        # WHY: Strip place_order from the tool definitions sent to the LLM.
        return [
            _to_openai_tool(tool)
            for tool in listed.tools
            if tool.name not in FORBIDDEN_LLM_TOOLS
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = await self._session.call_tool(name, arguments)
        return _extract_tool_payload(result)


async def _find_pending_confirmation(
    session: AsyncSession, user_id: UUID, profile: Profile
) -> Confirmation | None:
    cart = await session.scalar(select(Cart).where(Cart.user_id == user_id))
    if cart is None:
        return None
    view = await build_cart_view(session, user_id, cart, profile)
    if not view.items:
        return None
    now = datetime.now(UTC)
    return await session.scalar(
        select(Confirmation)
        .where(
            Confirmation.user_id == user_id,
            Confirmation.used_at.is_(None),
            Confirmation.expires_at > now,
            Confirmation.cart_version == view.version,
            Confirmation.cart_hash == view.cart_hash,
        )
        .order_by(Confirmation.created_at.desc())
        .limit(1)
    )


async def _load_history(
    session: AsyncSession, user_id: UUID, session_id: UUID, limit: int = 20
) -> list[dict[str, Any]]:
    # WHY: Always filter chat history strictly by user_id AND session_id.
    rows = (
        await session.execute(
            select(ChatMessage)
            .where(ChatMessage.user_id == user_id, ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id.desc())
            .limit(limit)
        )
    ).scalars().all()
    history: list[dict[str, Any]] = []
    for row in reversed(rows):
        if row.role in ("user", "assistant"):
            text = row.content.get("text", "") if isinstance(row.content, dict) else str(row.content)
            if text:
                history.append({"role": row.role, "content": text})
    return history


async def _save_message(
    session: AsyncSession, user_id: UUID, session_id: UUID, role: str, content: dict[str, Any]
) -> None:
    session.add(
        ChatMessage(user_id=user_id, session_id=session_id, role=role, content=content)
    )
    await session.commit()


async def run_agent_turn(
    session: AsyncSession,
    *,
    user_id: UUID,
    session_id: UUID | None,
    user_message: str,
    executor: ToolExecutorProtocol,
    llm: LLMClientProtocol | None = None,
    extra_context: str | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Run one streaming Genie turn and yield SSE events: {event, data}."""
    started = time.monotonic()
    sid = session_id or uuid4()
    total_in = 0
    total_out = 0
    tool_calls_used = 0
    model_used = ""
    provider_used = "primary"

    profile = await session.get(Profile, user_id)
    if profile is None:
        yield {
            "event": "error",
            "data": {"error_code": "NOT_FOUND", "message": "User profile not found."},
        }
        return

    prior_history = await _load_history(session, user_id, sid)
    await _save_message(session, user_id, sid, "user", {"text": user_message})
    # Release DB connection immediately before slow LLM/MCP HTTP calls.
    await session.commit()

    # Step 1: Strict whole-message confirmation path (ONLY when a valid preview is pending).
    if is_explicit_yes(user_message):
        pending = await _find_pending_confirmation(session, user_id, profile)
        if pending is not None:
            t0 = time.monotonic()
            yield {
                "event": "tool_call",
                "data": {"name": "place_order", "arguments": {"confirmation_id": pending.id}},
            }
            payload = await executor.call_tool("place_order", {"confirmation_id": pending.id})
            duration_ms = round((time.monotonic() - t0) * 1000)
            tool_calls_used += 1
            yield {
                "event": "tool_result",
                "data": {"name": "place_order", "duration_ms": duration_ms, "result": payload},
            }

            if payload.get("ok") and payload.get("order"):
                order = payload["order"]
                if order.get("status") == "NEEDS_SECOND_CONFIRMATION":
                    reply = (
                        f"This is a large order (Rs {order.get('total')}). "
                        "Please confirm again by clicking Confirm or replying 'yes' / 'haan'."
                    )
                    yield {
                        "event": "confirmation",
                        "data": {
                            "confirmation_id": order.get("confirmation_id"),
                            "level": 2,
                            "total": order.get("total"),
                            "eta_minutes": order.get("eta_minutes"),
                            "expires_at": order.get("expires_at"),
                            "warnings": ["LARGE_ORDER"],
                        },
                    }
                else:
                    reply = (
                        f"Order placed! ID: {order.get('order_id')}, "
                        f"total Rs {order.get('total')}, ETA ~{order.get('eta_minutes')} min."
                    )
                    yield {"event": "order", "data": order}
                    cart_view = await executor.call_tool("view_cart", {})
                    if cart_view.get("cart") is not None:
                        yield {"event": "cart", "data": cart_view["cart"]}
            else:
                reply = payload.get("message") or "Could not place the order. Please preview again."
                yield {
                    "event": "error",
                    "data": {
                        "error_code": payload.get("error_code", "ORDER_FAILED"),
                        "message": reply,
                    },
                }

            yield {"event": "token", "data": {"text": reply}}
            await _save_message(session, user_id, sid, "assistant", {"text": reply})
            yield {
                "event": "done",
                "data": {
                    "session_id": str(sid),
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "model": "human-confirm",
                    "provider_used": "server",
                    "tool_calls": tool_calls_used,
                    "latency_ms": round((time.monotonic() - started) * 1000),
                },
            }
            return

    # Step 2: Normal LLM tool loop (place_order stripped AND hard-refused).
    client = llm or OpenAICompatibleLLMClient()
    openai_tools = [
        t
        for t in await executor.list_tools_for_llm()
        if t.get("function", {}).get("name") not in FORBIDDEN_LLM_TOOLS
    ]
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": build_system_prompt(profile, extra_context=extra_context)},
        *prior_history,
        {"role": "user", "content": user_message},
    ]

    final_text = ""
    try:
        while True:
            resp = await client.complete(messages, openai_tools)
            total_in += resp.input_tokens
            total_out += resp.output_tokens
            model_used = resp.model or model_used
            provider_used = resp.provider_used or provider_used

            if not resp.tool_calls:
                final_text = resp.text or ""
                break

            assistant_tool_calls = []
            for tc in resp.tool_calls:
                entry: dict[str, Any] = {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.name, "arguments": tc.arguments_json},
                }
                if tc.extra_content:
                    # Gemini 3.x requires thought_signature round-tripped in extra_content.
                    entry["extra_content"] = tc.extra_content
                assistant_tool_calls.append(entry)

            messages.append(
                {
                    "role": "assistant",
                    "content": resp.text or None,
                    "tool_calls": assistant_tool_calls,
                }
            )

            hit_limit = False
            for tc in resp.tool_calls:
                # WHY: Defense-in-depth — refuse place_order even if a jailbroken model emits it.
                if tc.name in FORBIDDEN_LLM_TOOLS:
                    refused = {
                        "ok": False,
                        "error_code": "FORBIDDEN_TOOL",
                        "message": "place_order requires explicit human confirmation and cannot be called by the model.",
                    }
                    yield {
                        "event": "tool_result",
                        "data": {"name": tc.name, "duration_ms": 0, "result": refused},
                    }
                    messages.append(
                        {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(refused)}
                    )
                    continue

                if tool_calls_used >= MAX_TOOL_CALLS_PER_TURN:
                    hit_limit = True
                    capped = {
                        "ok": False,
                        "error_code": "TOOL_LIMIT_REACHED",
                        "message": f"Reached max {MAX_TOOL_CALLS_PER_TURN} tool calls for this turn.",
                    }
                    messages.append(
                        {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(capped)}
                    )
                    continue

                try:
                    args = json.loads(tc.arguments_json or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("Arguments must be a JSON object")
                except (json.JSONDecodeError, ValueError):
                    bad = {
                        "ok": False,
                        "error_code": "VALIDATION_ERROR",
                        "message": "Invalid JSON tool arguments.",
                    }
                    yield {
                        "event": "tool_result",
                        "data": {"name": tc.name, "duration_ms": 0, "result": bad},
                    }
                    messages.append(
                        {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(bad)}
                    )
                    continue

                yield {"event": "tool_call", "data": {"name": tc.name, "arguments": args}}
                t0 = time.monotonic()
                payload = await executor.call_tool(tc.name, args)
                duration_ms = round((time.monotonic() - t0) * 1000)
                tool_calls_used += 1

                yield {
                    "event": "tool_result",
                    "data": {"name": tc.name, "duration_ms": duration_ms, "result": payload},
                }

                if payload.get("cart") is not None and tc.name in ("add_to_cart", "view_cart"):
                    yield {"event": "cart", "data": payload["cart"]}
                if tc.name == "preview_order" and payload.get("ok") and payload.get("preview"):
                    yield {"event": "confirmation", "data": payload["preview"]}

                messages.append(
                    {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(payload)}
                )

            if hit_limit:
                final_text = (
                    resp.text
                    or f"I stopped after {MAX_TOOL_CALLS_PER_TURN} steps to stay concise. Could you narrow down what you'd like?"
                )
                break
    except Exception as exc:
        yield {
            "event": "error",
            "data": {"error_code": "LLM_ERROR", "message": f"Agent error: {type(exc).__name__}"},
        }
        return

    if final_text:
        yield {"event": "token", "data": {"text": final_text}}
    await _save_message(session, user_id, sid, "assistant", {"text": final_text})

    yield {
        "event": "done",
        "data": {
            "session_id": str(sid),
            "input_tokens": total_in,
            "output_tokens": total_out,
            "model": model_used,
            "provider_used": provider_used,
            "tool_calls": tool_calls_used,
            "latency_ms": round((time.monotonic() - started) * 1000),
        },
    }
