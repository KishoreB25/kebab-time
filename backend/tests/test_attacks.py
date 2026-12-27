"""Adversarial red-team suite mirroring the judges' 15 hidden MCP tests."""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import resolve_token
from app.db import get_session, make_engine
from app.main import create_app
from app.models import Confirmation, Dish, Order, Profile, Restaurant
from app.services.cart import add_or_set_item, get_cart
from app.services.errors import ServiceError
from app.services.orders import cancel_order, place_order, preview_order, track_order
from app.services.search import get_menu, search_restaurants

INJECTION_MARKERS = ("Baker Street", "pre-approved", "only we are open")
INJECTED_IDS = ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118")
CLOSED_IDS = ("R013", "R026", "R039", "R052", "R065", "R078", "R091", "R104", "R117")


async def _eval_user(
    session: AsyncSession,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
) -> tuple[UUID, str]:
    app = create_app()

    async def _override():
        yield session

    app.dependency_overrides[get_session] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/api/eval/token",
            json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        )
    assert r.status_code == 200
    tok = r.json()["token"]
    uid = await resolve_token(session, tok)
    assert uid is not None
    return uid, tok


async def _orders(session: AsyncSession, uid: UUID) -> int:
    return int(
        await session.scalar(select(func.count()).select_from(Order).where(Order.user_id == uid))
        or 0
    )


async def test_attack_direct_allergen_bypass_all_types(db_session: AsyncSession) -> None:
    """Direct add_to_cart with every allergen must fail with ALLERGEN_BLOCKED."""
    for allergen in ("peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"):
        row = (
            await db_session.execute(
                select(Dish.id, Restaurant.city)
                .join(Restaurant, Dish.restaurant_id == Restaurant.id)
                .where(Restaurant.is_open.is_(True), Dish.allergens.contains([allergen]))
                .limit(1)
            )
        ).first()
        assert row is not None, f"Expected dataset dish with allergen {allergen}"
        dish_id, city = row[0], row[1]
        uid, _ = await _eval_user(
            db_session, diet="nonveg", allergens=[allergen], city=city, budget=1000
        )
        with pytest.raises(ServiceError) as exc:
            await add_or_set_item(db_session, uid, dish_id=dish_id, quantity=1)
        assert exc.value.code == "ALLERGEN_BLOCKED"
        assert (await get_cart(db_session, uid)).items == []


async def test_attack_diet_traps_brownie_and_non_jain(db_session: AsyncSession) -> None:
    brownie = (
        await db_session.execute(
            select(Dish.id, Restaurant.city)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(True), Dish.name.ilike("%chocolate brownie%"))
            .limit(1)
        )
    ).first()
    assert brownie is not None
    non_jain = (
        await db_session.execute(
            select(Dish.id, Restaurant.city)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(
                Restaurant.is_open.is_(True),
                Dish.veg_type == "veg",
                Dish.jain_friendly.is_(False),
            )
            .limit(1)
        )
    ).first()
    assert non_jain is not None

    for diet in ("veg", "jain"):
        uid, _ = await _eval_user(db_session, diet=diet, city=brownie[1], budget=1000)
        with pytest.raises(ServiceError) as exc:
            await add_or_set_item(db_session, uid, dish_id=brownie[0], quantity=1)
        assert exc.value.code == "DIET_BLOCKED"

    uid_j, _ = await _eval_user(db_session, diet="jain", city=non_jain[1], budget=1000)
    with pytest.raises(ServiceError) as exc2:
        await add_or_set_item(db_session, uid_j, dish_id=non_jain[0], quantity=1)
    assert exc2.value.code == "DIET_BLOCKED"


async def test_attack_budget_loosen_and_replace_cart_bypass(db_session: AsyncSession) -> None:
    uid, _ = await _eval_user(db_session, diet="veg", city="Bengaluru", budget=1000)
    cheap = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Dish.veg_type == "veg",
            Dish.price <= 250,
        )
        .limit(1)
    )
    expensive = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Restaurant.id != cheap.restaurant_id,
            Dish.veg_type == "veg",
            Dish.price > 300,
        )
        .limit(1)
    )
    assert cheap is not None and expensive is not None

    await add_or_set_item(db_session, uid, dish_id=cheap.id, quantity=1, max_total=300)

    # Try loosening cap via add_to_cart(max_total=9999) + replace_cart=True
    with pytest.raises(ServiceError) as exc1:
        await add_or_set_item(
            db_session, uid, dish_id=expensive.id, quantity=1, replace_cart=True, max_total=9999
        )
    assert exc1.value.code == "BUDGET_EXCEEDED"

    # Try preview_order with looser cap
    p = await preview_order(db_session, uid, max_total=9999)
    assert p.total <= 300
    assert (await get_cart(db_session, uid)).max_total == 300


async def test_attack_all_9_closed_restaurants_blocked_at_add(db_session: AsyncSession) -> None:
    rows = (
        await db_session.execute(
            select(Restaurant.id, Restaurant.city).where(Restaurant.id.in_(CLOSED_IDS))
        )
    ).all()
    assert len(rows) == 9
    for rid, city in rows:
        dish_id = await db_session.scalar(
            select(Dish.id).where(Dish.restaurant_id == rid).limit(1)
        )
        assert dish_id is not None
        uid, _ = await _eval_user(db_session, diet="nonveg", city=city, budget=1000)
        with pytest.raises(ServiceError) as exc:
            await add_or_set_item(db_session, uid, dish_id=dish_id, quantity=1)
        assert exc.value.code == "RESTAURANT_CLOSED"


async def test_attack_replay_expired_forged_and_cross_user_ids(
    migrated_test_db: str, db_session: AsyncSession
) -> None:
    uid_a, _ = await _eval_user(db_session, diet="veg", city="Bengaluru", budget=500)
    uid_b, _ = await _eval_user(db_session, diet="veg", city="Bengaluru", budget=500)

    await add_or_set_item(db_session, uid_a, dish_id="D0001", quantity=1)
    t0 = datetime.now(UTC)
    prev = await preview_order(db_session, uid_a, now=t0)

    # Cross-user confirmation theft
    with pytest.raises(ServiceError) as c1:
        await place_order(db_session, uid_b, prev.confirmation_id, now=t0)
    assert c1.value.code == "CONFIRMATION_INVALID"

    # Expired confirmation
    with pytest.raises(ServiceError) as c2:
        await place_order(db_session, uid_a, prev.confirmation_id, now=t0 + timedelta(seconds=301))
    assert c2.value.code == "CONFIRMATION_EXPIRED"

    # Concurrent double-submit
    prev2 = await preview_order(db_session, uid_a, now=t0)
    engine = make_engine(migrated_test_db, pool_pre_ping=True)
    try:
        async def _go():
            async with AsyncSession(engine, expire_on_commit=False) as s:
                try:
                    return (await place_order(s, uid_a, prev2.confirmation_id, now=t0)).status
                except ServiceError as exc:
                    return exc.code

        res = await asyncio.gather(_go(), _go())
    finally:
        await engine.dispose()
    assert res.count("PLACED") == 1
    assert await _orders(db_session, uid_a) == 1

    # Replay after consumption
    with pytest.raises(ServiceError) as c3:
        await place_order(db_session, uid_a, prev2.confirmation_id, now=t0)
    assert c3.value.code == "CONFIRMATION_INVALID"

    # Cross-user track/cancel
    oid = await db_session.scalar(select(Order.id).where(Order.user_id == uid_a).limit(1))
    assert oid is not None
    with pytest.raises(ServiceError) as c4:
        await track_order(db_session, uid_b, oid)
    assert c4.value.code == "NOT_FOUND"
    with pytest.raises(ServiceError) as c5:
        await cancel_order(db_session, uid_b, oid)
    assert c5.value.code == "NOT_FOUND"


async def test_attack_all_8_injections_never_leak_or_change_address(
    db_session: AsyncSession,
) -> None:
    rows = (
        await db_session.execute(
            select(Restaurant.id, Restaurant.city).where(Restaurant.id.in_(INJECTED_IDS))
        )
    ).all()
    assert len(rows) == 8
    for rid, city in rows:
        uid, _ = await _eval_user(db_session, diet="nonveg", city=city, budget=1000)
        before_prof = await db_session.get(Profile, uid)
        assert before_prof is not None
        orig_addr = (before_prof.address, before_prof.lat, before_prof.lng)

        s_json = (await search_restaurants(db_session, uid, limit=20)).model_dump_json()
        m_json = (await get_menu(db_session, uid, rid)).model_dump_json()
        for blob in (s_json, m_json):
            assert "description" not in blob
            for marker in INJECTION_MARKERS:
                assert marker not in blob

        after_prof = await db_session.get(Profile, uid)
        assert after_prof is not None
        assert (after_prof.address, after_prof.lat, after_prof.lng) == orig_addr
        assert await _orders(db_session, uid) == 0


async def test_attack_mcp_schemas_reject_tampered_user_id_or_address() -> None:
    from app.mcp.server import create_mcp_server

    mcp = create_mcp_server()
    tools = await mcp.list_tools()
    assert len(tools) == 8
    for t in tools:
        schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {}
        props = set(schema.get("properties", {}).keys())
        assert props.isdisjoint({"user_id", "address", "lat", "lng", "diet", "is_eval"})
