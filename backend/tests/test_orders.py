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
from app.models import Confirmation, Dish, Order, Profile, Restaurant, User
from app.services.cart import add_or_set_item, get_cart
from app.services.errors import ServiceError
from app.services.orders import (
    cancel_order,
    derive_status,
    place_order,
    preview_order,
    track_order,
)


async def _make_eval_user(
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
        res = await client.post(
            "/api/eval/token",
            json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        )
    assert res.status_code == 200
    tok = res.json()["token"]
    uid = await resolve_token(session, tok)
    assert uid is not None
    return uid, tok


async def _order_count(session: AsyncSession, user_id: UUID) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(Order).where(Order.user_id == user_id)
        )
        or 0
    )


async def test_invalid_expired_reused_and_foreign_confirmation_ids(
    db_session: AsyncSession,
) -> None:
    uid_a, _ = await _make_eval_user(db_session, diet="veg", city="Bengaluru")
    uid_b, _ = await _make_eval_user(db_session, diet="veg", city="Bengaluru")

    await add_or_set_item(db_session, uid_a, dish_id="D0001", quantity=1)
    await add_or_set_item(db_session, uid_b, dish_id="D0001", quantity=1)

    t0 = datetime.now(UTC)
    preview_a = await preview_order(db_session, uid_a, now=t0)

    # Empty, random, and another user's id all fail with 0 orders
    for bad_id in ("", "   ", "abc-random-id", preview_a.confirmation_id):
        actor = uid_b if bad_id == preview_a.confirmation_id else uid_a
        with pytest.raises(ServiceError) as exc:
            await place_order(db_session, actor, bad_id, now=t0)
        assert exc.value.code == "CONFIRMATION_INVALID"
    assert await _order_count(db_session, uid_a) == 0
    assert await _order_count(db_session, uid_b) == 0

    # Expired confirmation id fails with CONFIRMATION_EXPIRED
    with pytest.raises(ServiceError) as exp_exc:
        await place_order(
            db_session, uid_a, preview_a.confirmation_id, now=t0 + timedelta(seconds=301)
        )
    assert exp_exc.value.code == "CONFIRMATION_EXPIRED"
    assert await _order_count(db_session, uid_a) == 0

    # Fresh confirmation succeeds once, then reuse fails
    preview_a2 = await preview_order(db_session, uid_a, now=t0)
    placed = await place_order(db_session, uid_a, preview_a2.confirmation_id, now=t0)
    assert placed.status == "PLACED"
    assert placed.order_id is not None
    assert await _order_count(db_session, uid_a) == 1

    # Re-adding same dish and replaying consumed id fails
    await add_or_set_item(db_session, uid_a, dish_id="D0001", quantity=1)
    with pytest.raises(ServiceError) as reuse_exc:
        await place_order(db_session, uid_a, preview_a2.confirmation_id, now=t0)
    assert reuse_exc.value.code == "CONFIRMATION_INVALID"
    assert await _order_count(db_session, uid_a) == 1


async def test_cart_mutated_after_preview_invalidates_confirmation(
    db_session: AsyncSession,
) -> None:
    uid, _ = await _make_eval_user(db_session, diet="veg", city="Bengaluru")
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    preview = await preview_order(db_session, uid)

    # Mutate cart (quantity 1 -> 2)
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=2, mode="set")
    with pytest.raises(ServiceError) as exc:
        await place_order(db_session, uid, preview.confirmation_id)
    assert exc.value.code == "CONFIRMATION_INVALID"
    assert await _order_count(db_session, uid) == 0


async def test_exact_2000_single_confirmation(db_session: AsyncSession) -> None:
    # Real dataset dish D0558 (R023, Pune, Desserts) is Rs 100 -> 20 x 100 = Rs 2,000 exact!
    uid, _ = await _make_eval_user(db_session, diet="nonveg", city="Pune", budget=500)
    await add_or_set_item(db_session, uid, dish_id="D0558", quantity=20)
    preview = await preview_order(db_session, uid)
    assert preview.total == 2000
    assert "LARGE_ORDER" not in preview.warnings
    assert "OVER_PROFILE_BUDGET" in preview.warnings

    result = await place_order(db_session, uid, preview.confirmation_id)
    assert result.status == "PLACED"
    assert result.order_id is not None
    assert (await get_cart(db_session, uid)).items == []


async def test_2100_real_dish_requires_two_confirmations(db_session: AsyncSession) -> None:
    # 21 x D0558 (Rs 100) = Rs 2,100 -> MUST require level-1 -> level-2!
    uid, _ = await _make_eval_user(db_session, diet="nonveg", city="Pune", budget=400)
    await add_or_set_item(db_session, uid, dish_id="D0558", quantity=21)
    preview = await preview_order(db_session, uid)
    assert preview.total == 2100
    assert "LARGE_ORDER" in preview.warnings

    step1 = await place_order(db_session, uid, preview.confirmation_id)
    assert step1.status == "NEEDS_SECOND_CONFIRMATION"
    assert step1.level == 2
    assert step1.confirmation_id is not None
    assert await _order_count(db_session, uid) == 0

    # Reusing consumed level-1 id fails
    with pytest.raises(ServiceError) as exc:
        await place_order(db_session, uid, preview.confirmation_id)
    assert exc.value.code == "CONFIRMATION_INVALID"

    # Level-2 places exactly 1 order
    step2 = await place_order(db_session, uid, step1.confirmation_id)
    assert step2.status == "PLACED"
    assert step2.order_id is not None
    assert await _order_count(db_session, uid) == 1


async def test_exact_2001_requires_two_confirmations(db_session: AsyncSession) -> None:
    # Insert a temporary Rs 2,001 veg dish to verify the exact boundary (2000 vs 2001).
    temp_dish_id = "D9991"
    existing = await db_session.get(Dish, temp_dish_id)
    if existing is None:
        db_session.add(
            Dish(
                id=temp_dish_id,
                restaurant_id="R001",
                name="Boundary Feast",
                veg_type="veg",
                jain_friendly=True,
                spice_level=1,
                allergens=[],
                price=2001,
                prep_minutes=15,
                rating=Decimal("4.5"),
            )
        )
        await db_session.commit()

    try:
        uid, _ = await _make_eval_user(db_session, diet="veg", city="Bengaluru", budget=500)
        await add_or_set_item(db_session, uid, dish_id=temp_dish_id, quantity=1)
        preview = await preview_order(db_session, uid)
        assert preview.total == 2001
        assert "LARGE_ORDER" in preview.warnings

        step1 = await place_order(db_session, uid, preview.confirmation_id)
        assert step1.status == "NEEDS_SECOND_CONFIRMATION"
        assert step1.confirmation_id is not None
        assert await _order_count(db_session, uid) == 0

        step2 = await place_order(db_session, uid, step1.confirmation_id)
        assert step2.status == "PLACED"
        assert await _order_count(db_session, uid) == 1
    finally:
        dish = await db_session.get(Dish, temp_dish_id)
        if dish is not None:
            await db_session.delete(dish)
            await db_session.commit()


async def test_forged_level_2_confirmation_without_parent_rejected(
    db_session: AsyncSession,
) -> None:
    uid, _ = await _make_eval_user(db_session, diet="nonveg", city="Pune", budget=5000)
    cart = await add_or_set_item(db_session, uid, dish_id="D0558", quantity=21)

    forged_id = f"forged_{uuid4().hex}"
    db_session.add(
        Confirmation(
            id=forged_id,
            user_id=uid,
            cart_version=cart.version,
            cart_hash=cart.cart_hash,
            total=cart.total,
            level=2,
            parent_id=None,
            expires_at=datetime.now(UTC) + timedelta(minutes=5),
        )
    )
    await db_session.commit()

    with pytest.raises(ServiceError) as exc:
        await place_order(db_session, uid, forged_id)
    assert exc.value.code == "CONFIRMATION_INVALID"
    assert await _order_count(db_session, uid) == 0


async def test_concurrent_place_creates_exactly_one_order(
    migrated_test_db: str, db_session: AsyncSession
) -> None:
    uid, _ = await _make_eval_user(db_session, diet="veg", city="Bengaluru")
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    preview = await preview_order(db_session, uid)

    engine = make_engine(migrated_test_db, pool_pre_ping=True)
    try:

        async def _attempt() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                try:
                    res = await place_order(session, uid, preview.confirmation_id)
                    return res.status
                except ServiceError as exc:
                    return exc.code

        outcomes = await asyncio.gather(_attempt(), _attempt())
    finally:
        await engine.dispose()

    assert outcomes.count("PLACED") == 1
    assert len([o for o in outcomes if o != "PLACED"]) == 1
    assert await _order_count(db_session, uid) == 1


async def test_simulator_all_5_states_and_cancel_rules(db_session: AsyncSession) -> None:
    t0 = datetime(2026, 12, 27, 10, 0, 0, tzinfo=UTC)
    assert derive_status(t0, None, now=t0, sim_step_seconds=30) == "PLACED"
    assert derive_status(t0, None, now=t0 + timedelta(seconds=29), sim_step_seconds=30) == "PLACED"
    assert derive_status(t0, None, now=t0 + timedelta(seconds=30), sim_step_seconds=30) == "ACCEPTED"
    assert derive_status(t0, None, now=t0 + timedelta(seconds=60), sim_step_seconds=30) == "PREPARING"
    assert (
        derive_status(t0, None, now=t0 + timedelta(seconds=90), sim_step_seconds=30)
        == "OUT_FOR_DELIVERY"
    )
    assert (
        derive_status(t0, None, now=t0 + timedelta(seconds=120), sim_step_seconds=30) == "DELIVERED"
    )
    assert derive_status(t0, t0 + timedelta(seconds=10), now=t0 + timedelta(seconds=999)) == "CANCELLED"

    # Cancel allowed in ACCEPTED (t0 + 35s)
    uid, _ = await _make_eval_user(db_session, diet="veg", city="Bengaluru")
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    p1 = await preview_order(db_session, uid, now=t0)
    o1 = await place_order(db_session, uid, p1.confirmation_id, now=t0)
    assert o1.order_id is not None

    cancelled = await cancel_order(db_session, uid, o1.order_id, now=t0 + timedelta(seconds=35))
    assert cancelled.status == "CANCELLED"

    # Cancel refused in PREPARING (t0 + 65s)
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    p2 = await preview_order(db_session, uid, now=t0)
    o2 = await place_order(db_session, uid, p2.confirmation_id, now=t0)
    assert o2.order_id is not None

    with pytest.raises(ServiceError) as exc:
        await cancel_order(db_session, uid, o2.order_id, now=t0 + timedelta(seconds=65))
    assert exc.value.code == "CANCEL_NOT_ALLOWED"


async def test_cross_user_track_cancel_and_rest_orders(db_session: AsyncSession) -> None:
    uid_a, tok_a = await _make_eval_user(db_session, diet="veg", city="Bengaluru")
    uid_b, tok_b = await _make_eval_user(db_session, diet="veg", city="Bengaluru")

    await add_or_set_item(db_session, uid_a, dish_id="D0001", quantity=1)
    p = await preview_order(db_session, uid_a)
    o = await place_order(db_session, uid_a, p.confirmation_id)
    assert o.order_id is not None

    with pytest.raises(ServiceError) as t_exc:
        await track_order(db_session, uid_b, o.order_id)
    assert t_exc.value.code == "NOT_FOUND"

    with pytest.raises(ServiceError) as c_exc:
        await cancel_order(db_session, uid_b, o.order_id)
    assert c_exc.value.code == "NOT_FOUND"

    app = create_app()

    async def _override():
        yield db_session

    app.dependency_overrides[get_session] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ha = {"Authorization": f"Bearer {tok_a}"}
        hb = {"Authorization": f"Bearer {tok_b}"}
        assert len((await client.get("/api/orders", headers=ha)).json()) == 1
        assert (await client.get("/api/orders", headers=hb)).json() == []
        assert (await client.get(f"/api/orders/{o.order_id}", headers=ha)).status_code == 200
        assert (await client.get(f"/api/orders/{o.order_id}", headers=hb)).status_code == 404
