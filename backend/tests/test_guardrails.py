from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import resolve_token
from app.db import get_session
from app.main import create_app
from app.models import Dish, Order, Profile, Restaurant
from app.services.cart import add_or_set_item
from app.services.errors import ServiceError
from app.services.orders import place_order, preview_order


async def _make_user(
    session: AsyncSession,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
) -> UUID:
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
    uid = await resolve_token(session, res.json()["token"])
    assert uid is not None
    return uid


async def _order_count(session: AsyncSession, user_id: UUID) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(Order).where(Order.user_id == user_id)
        )
        or 0
    )


async def test_profile_gains_allergen_after_preview_blocks_place_order(
    db_session: AsyncSession,
) -> None:
    dish = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Dish.veg_type == "veg",
            Dish.allergens.contains(["peanut"]),
        )
        .limit(1)
    )
    assert dish is not None

    uid = await _make_user(db_session, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    await add_or_set_item(db_session, uid, dish_id=dish.id, quantity=1)
    preview = await preview_order(db_session, uid)

    # User updates profile to add peanut allergy AFTER preview!
    profile = await db_session.get(Profile, uid)
    assert profile is not None
    profile.allergens = ["peanut"]
    await db_session.commit()

    with pytest.raises(ServiceError) as exc:
        await place_order(db_session, uid, preview.confirmation_id)
    assert exc.value.code == "ALLERGEN_BLOCKED"
    assert await _order_count(db_session, uid) == 0


async def test_restaurant_closes_after_preview_blocks_place_order(
    db_session: AsyncSession,
) -> None:
    uid = await _make_user(db_session, diet="veg", city="Bengaluru", budget=500)
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    preview = await preview_order(db_session, uid)

    rest = await db_session.get(Restaurant, "R001")
    assert rest is not None
    rest.is_open = False
    await db_session.commit()

    try:
        with pytest.raises(ServiceError) as exc:
            await place_order(db_session, uid, preview.confirmation_id)
        assert exc.value.code == "RESTAURANT_CLOSED"
        assert await _order_count(db_session, uid) == 0
    finally:
        rest.is_open = True
        await db_session.commit()


async def test_budget_cap_set_at_preview_tightens_and_blocks(
    db_session: AsyncSession,
) -> None:
    uid = await _make_user(db_session, diet="veg", city="Bengaluru", budget=500)
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)  # Rs 343

    # Passing tighter max_total=300 at preview must block!
    with pytest.raises(ServiceError) as exc:
        await preview_order(db_session, uid, max_total=300)
    assert exc.value.code == "BUDGET_EXCEEDED"

    # Passing max_total=400 succeeds, then looser preview_order(max_total=900) keeps 400!
    p1 = await preview_order(db_session, uid, max_total=400)
    assert p1.confirmation_id
    with pytest.raises(ServiceError) as exc2:
        await add_or_set_item(db_session, uid, dish_id="D0001", quantity=2, mode="set", max_total=900)
    assert exc2.value.code == "BUDGET_EXCEEDED"


async def test_profile_budget_warns_but_does_not_block(db_session: AsyncSession) -> None:
    # Default profile budget Rs 200; D0001 is Rs 343 -> warning only, still places!
    uid = await _make_user(db_session, diet="veg", city="Bengaluru", budget=200)
    await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    preview = await preview_order(db_session, uid)
    assert "OVER_PROFILE_BUDGET" in preview.warnings

    placed = await place_order(db_session, uid, preview.confirmation_id)
    assert placed.status == "PLACED"
    assert await _order_count(db_session, uid) == 1
