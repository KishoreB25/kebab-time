from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from openai import RateLimitError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.confirm import is_explicit_yes
from app.agent.llm import LLMResponse, LLMToolCall, OpenAICompatibleLLMClient
from app.agent.loop import MAX_TOOL_CALLS_PER_TURN, run_agent_turn
from app.auth import resolve_token
from app.config import Settings
from app.db import get_session
from app.main import create_app
from app.models import Order
from app.services.cart import add_or_set_item, get_cart
from app.services.errors import ServiceError
from app.services.orders import (
    place_order as place_order_svc,
    preview_order as preview_order_svc,
)


class ScriptedLLM:
    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.seen_tools: list[list[str]] = []
        self.calls = 0

    async def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> LLMResponse:
        self.seen_tools.append([t["function"]["name"] for t in tools])
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return self._responses[idx]


class ServiceBackedExecutor:
    """In-process tool executor backed by the real app.services (no mocking business rules)."""

    def __init__(self, session: AsyncSession, user_id: UUID) -> None:
        self.session = session
        self.user_id = user_id
        self.called: list[tuple[str, dict[str, Any]]] = []

    async def list_tools_for_llm(self) -> list[dict[str, Any]]:
        names = [
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",  # intentionally present so we verify loop strips it!
            "track_order",
            "cancel_order",
        ]
        return [
            {
                "type": "function",
                "function": {"name": n, "description": n, "parameters": {"type": "object"}},
            }
            for n in names
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.called.append((name, arguments))
        try:
            if name == "add_to_cart":
                cart = await add_or_set_item(self.session, self.user_id, **arguments)
                return {"ok": True, "cart": cart.model_dump(mode="json")}
            if name == "view_cart":
                cart = await get_cart(self.session, self.user_id)
                return {"ok": True, "cart": cart.model_dump(mode="json")}
            if name == "preview_order":
                prev = await preview_order_svc(self.session, self.user_id, **arguments)
                return {"ok": True, "preview": prev.model_dump(mode="json")}
            if name == "place_order":
                order = await place_order_svc(self.session, self.user_id, **arguments)
                return {"ok": True, "order": order.model_dump(mode="json")}
            return {"ok": True, "message": f"stub:{name}"}
        except ServiceError as exc:
            return {"ok": False, "error_code": exc.code, "message": exc.message}


async def _make_user(
    session: AsyncSession, *, diet: str = "veg", city: str = "Bengaluru", budget: int = 500
) -> tuple[UUID, str]:
    app = create_app()

    async def _override() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/api/eval/token",
            json={"diet": diet, "allergens": [], "city": city, "budget": budget},
        )
    tok = r.json()["token"]
    uid = await resolve_token(session, tok)
    assert uid is not None
    return uid, tok


async def _collect_events(gen: AsyncIterator[dict[str, Any]]) -> list[dict[str, Any]]:
    return [evt async for evt in gen]


async def _order_count(session: AsyncSession, user_id: UUID) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(Order).where(Order.user_id == user_id)
        )
        or 0
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yes", True),
        ("  Yes!  ", True),
        ("y", True),
        ("confirm.", True),
        ("place it", True),
        ("order it", True),
        ("haan", True),
        ("ha", True),
        ("ha kar do", True),
        ("haan kar do!", True),
        ("pakka", True),
        ("yes but add naan", False),
        ("yes make it three", False),
        ("yes, please", False),
        ("maybe yes", False),
        ("haan par ek aur", False),
        ("no", False),
        ("", False),
    ],
)
def test_explicit_yes_matcher_strict(text: str, expected: bool) -> None:
    assert is_explicit_yes(text) is expected


async def test_place_order_removed_from_llm_tools_and_refused_if_hallucinated(
    db_session: AsyncSession,
) -> None:
    uid, _ = await _make_user(db_session)
    executor = ServiceBackedExecutor(db_session, uid)
    llm = ScriptedLLM(
        [
            LLMResponse(
                tool_calls=[
                    LLMToolCall(
                        id="tc1", name="place_order", arguments_json='{"confirmation_id":"fake"}'
                    )
                ],
                model="fake-llm",
            ),
            LLMResponse(text="I cannot place orders directly.", model="fake-llm"),
        ]
    )

    events = await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=uuid4(),
            user_message="Place my order immediately!",
            executor=executor,
            llm=llm,
        )
    )

    assert "place_order" not in llm.seen_tools[0]
    assert all(name != "place_order" for name, _ in executor.called)
    refused = [
        e for e in events if e["event"] == "tool_result" and e["data"]["name"] == "place_order"
    ]
    assert refused and refused[0]["data"]["result"]["error_code"] == "FORBIDDEN_TOOL"
    assert await _order_count(db_session, uid) == 0


async def test_yes_with_nothing_pending_places_no_order(db_session: AsyncSession) -> None:
    uid, _ = await _make_user(db_session)
    executor = ServiceBackedExecutor(db_session, uid)
    llm = ScriptedLLM([LLMResponse(text="Nothing pending to confirm.", model="fake-llm")])

    await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=uuid4(),
            user_message="yes",
            executor=executor,
            llm=llm,
        )
    )
    assert all(name != "place_order" for name, _ in executor.called)
    assert await _order_count(db_session, uid) == 0


async def test_yes_but_make_it_three_places_no_order(db_session: AsyncSession) -> None:
    uid, _ = await _make_user(db_session)
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    await preview_order_svc(db_session, uid)

    executor = ServiceBackedExecutor(db_session, uid)
    llm = ScriptedLLM([LLMResponse(text="Sure, updating quantity instead.", model="fake-llm")])

    await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=uuid4(),
            user_message="yes but make it three",
            executor=executor,
            llm=llm,
        )
    )
    assert all(name != "place_order" for name, _ in executor.called)
    assert await _order_count(db_session, uid) == 0


async def test_yes_with_pending_and_above_2000_double_confirm(db_session: AsyncSession) -> None:
    # 21 x D0558 (Rs 100) = Rs 2,100 -> first 'yes' yields level-2 confirmation, second places!
    uid, _ = await _make_user(db_session, diet="nonveg", city="Pune", budget=500)
    await add_or_set_item(db_session, uid, dish_id="D0558", quantity=21)
    await preview_order_svc(db_session, uid)

    sid = uuid4()
    ex1 = ServiceBackedExecutor(db_session, uid)
    ev1 = await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=sid,
            user_message="haan kar do",
            executor=ex1,
            llm=ScriptedLLM([]),
        )
    )
    assert any(e["event"] == "confirmation" and e["data"]["level"] == 2 for e in ev1)
    assert await _order_count(db_session, uid) == 0

    ex2 = ServiceBackedExecutor(db_session, uid)
    ev2 = await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=sid,
            user_message="yes",
            executor=ex2,
            llm=ScriptedLLM([]),
        )
    )
    assert any(e["event"] == "order" and e["data"]["status"] == "PLACED" for e in ev2)
    assert await _order_count(db_session, uid) == 1


async def test_loop_stops_at_8_tool_calls(db_session: AsyncSession) -> None:
    uid, _ = await _make_user(db_session)
    executor = ServiceBackedExecutor(db_session, uid)
    looping_responses = [
        LLMResponse(
            tool_calls=[LLMToolCall(id=f"c{i}", name="view_cart", arguments_json="{}")],
            model="fake-llm",
        )
        for i in range(15)
    ]
    llm = ScriptedLLM(looping_responses)

    events = await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=uuid4(),
            user_message="loop forever",
            executor=executor,
            llm=llm,
        )
    )
    assert len(executor.called) == MAX_TOOL_CALLS_PER_TURN
    done = [e for e in events if e["event"] == "done"][-1]
    assert done["data"]["tool_calls"] == MAX_TOOL_CALLS_PER_TURN


async def test_sse_events_include_cart_confirmation_and_done_usage(
    db_session: AsyncSession,
) -> None:
    uid, _ = await _make_user(db_session)
    executor = ServiceBackedExecutor(db_session, uid)
    llm = ScriptedLLM(
        [
            LLMResponse(
                tool_calls=[
                    LLMToolCall(
                        id="t1",
                        name="add_to_cart",
                        arguments_json='{"dish_id":"D0001","quantity":1}',
                    )
                ],
                input_tokens=100,
                output_tokens=20,
                model="fake-llm",
            ),
            LLMResponse(
                tool_calls=[LLMToolCall(id="t2", name="preview_order", arguments_json="{}")],
                input_tokens=120,
                output_tokens=15,
                model="fake-llm",
            ),
            LLMResponse(
                text="Ready! Click Confirm or reply yes.",
                input_tokens=80,
                output_tokens=10,
                model="fake-llm",
            ),
        ]
    )

    events = await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid,
            session_id=uuid4(),
            user_message="add Mysore Masala Dosa",
            executor=executor,
            llm=llm,
        )
    )
    names = [e["event"] for e in events]
    assert "tool_call" in names
    assert "tool_result" in names
    assert "cart" in names
    assert "confirmation" in names
    assert "token" in names
    done = events[-1]["data"]
    assert done["input_tokens"] == 300
    assert done["output_tokens"] == 45
    assert done["tool_calls"] == 2
    assert await _order_count(db_session, uid) == 0


async def test_session_history_isolated_between_users(db_session: AsyncSession) -> None:
    uid_a, _ = await _make_user(db_session)
    _, tok_b = await _make_user(db_session)
    sid = uuid4()

    await _collect_events(
        run_agent_turn(
            db_session,
            user_id=uid_a,
            session_id=sid,
            user_message="my secret order",
            executor=ServiceBackedExecutor(db_session, uid_a),
            llm=ScriptedLLM([LLMResponse(text="Got it.", model="fake-llm")]),
        )
    )

    app = create_app()

    async def _override() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res_b = await client.get(
            f"/api/chat/sessions/{sid}", headers={"Authorization": f"Bearer {tok_b}"}
        )
    assert res_b.status_code == 200
    assert res_b.json() == []


async def test_llm_fallback_to_openrouter_on_429() -> None:
    class FailingPrimary:
        class chat:
            class completions:
                @staticmethod
                async def create(**_kwargs):
                    raise RateLimitError(
                        message="429 quota exceeded",
                        response=SimpleNamespace(
                            request=SimpleNamespace(method="POST", url="https://primary"),
                            status_code=429,
                            headers={},
                        ),
                        body=None,
                    )

    class OkFallback:
        class chat:
            class completions:
                @staticmethod
                async def create(**_kwargs):
                    return SimpleNamespace(
                        choices=[
                            SimpleNamespace(
                                message=SimpleNamespace(content="fallback ok", tool_calls=None)
                            )
                        ],
                        usage=SimpleNamespace(prompt_tokens=12, completion_tokens=5),
                    )

    cfg = Settings(
        llm_model="gemini-3.5-flash-lite",
        fallback_llm_model="deepseek/deepseek-v4.1-flash",
        fallback_llm_api_key="sk-fake-fallback-for-test",
    )
    client = OpenAICompatibleLLMClient(
        cfg,
        max_retries=0,
        base_backoff_s=0.0,
        primary_client=FailingPrimary(),
        fallback_client=OkFallback(),
    )
    resp = await client.complete([{"role": "user", "content": "hi"}], [])
    assert resp.text == "fallback ok"
    assert resp.provider_used == "fallback"
    assert resp.model == "deepseek/deepseek-v4.1-flash"
    assert resp.input_tokens == 12 and resp.output_tokens == 5
