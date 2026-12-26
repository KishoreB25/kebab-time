from collections.abc import AsyncIterator
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import resolve_token
from app.db import get_session
from app.main import create_app
from app.models import Dish, Restaurant
from app.services.cart import add_or_set_item, get_cart
from app.services.errors import ServiceError


@pytest.fixture
async def api_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _override_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _make_user(
    client: AsyncClient,
    session: AsyncSession,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
) -> tuple[UUID, dict[str, str]]:
    res = await client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    tok = res.json()["token"]
    uid = await resolve_token(session, tok)
    assert uid is not None
    return uid, {"Authorization": f"Bearer {tok}"}


async def test_add_D0001_safe_user_succeeds(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    uid, headers = await _make_user(api_client, db_session, diet="veg", city="Bengaluru")
    cart = await add_or_set_item(db_session, uid, dish_id="D0001", quantity=1)
    assert cart.restaurant_id == "R001"
    assert cart.total == 343
    assert cart.item_count == 1
    assert cart.version == 1
    assert cart.eta_minutes is not None and cart.eta_minutes > 0

    res = await api_client.get("/api/cart", headers=headers)
    assert res.status_code == 200
    assert res.json()["total"] == 343
    assert res.json()["items"][0]["dish_id"] == "D0001"


async def test_add_unsafe_or_closed_dish_fails_no_mutation(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    uid, _ = await _make_user(
        api_client, db_session, diet="veg", allergens=["peanut"], city="Bengaluru"
    )

    # Non-veg dish (D0002 Chettinad Chicken)
    with pytest.raises(ServiceError) as exc1:
        await add_or_set_item(db_session, uid, dish_id="D0002", quantity=1)
    assert exc1.value.code == "DIET_BLOCKED"

    # Closed restaurant dish (R013 in Bengaluru)
    closed_dish = await db_session.scalar(
        select(Dish).where(Dish.restaurant_id == "R013").limit(1)
    )
    assert closed_dish is not None
    with pytest.raises(ServiceError) as exc2:
        await add_or_set_item(db_session, uid, dish_id=closed_dish.id, quantity=1)
    assert exc2.value.code == "RESTAURANT_CLOSED"

    # Peanut dish in Bengaluru
    peanut_dish = await db_session.scalar(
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
    assert peanut_dish is not None
    with pytest.raises(ServiceError) as exc3:
        await add_or_set_item(db_session, uid, dish_id=peanut_dish.id, quantity=1)
    assert exc3.value.code == "ALLERGEN_BLOCKED"

    empty = await get_cart(db_session, uid)
    assert empty.items == []
    assert empty.version == 0


async def test_cart_conflict_and_replace_cart_keeps_limits(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    uid, _ = await _make_user(api_client, db_session, diet="veg", city="Bengaluru")
    # Pick a cheap veg dish (< 300) at R001 and another cheap veg dish at a DIFFERENT open restaurant
    d1 = await db_session.scalar(
        select(Dish).where(
            Dish.restaurant_id == "R001",
            Dish.veg_type == "veg",
            Dish.price <= 300,
        )
    )
    d2_dairy = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Restaurant.id != "R001",
            Dish.veg_type == "veg",
            Dish.price <= 300,
            Dish.allergens.contains(["dairy"]),
        )
    )
    d2 = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Restaurant.id != "R001",
            Dish.veg_type == "veg",
            Dish.price <= 300,
            ~Dish.allergens.contains(["dairy"]),
        )
    )
    assert d1 is not None and d2 is not None and d2_dairy is not None

    c1 = await add_or_set_item(
        db_session,
        uid,
        dish_id=d1.id,
        quantity=1,
        max_total=300,
        exclude_allergens=["dairy"],
    )
    assert c1.max_total == 300
    assert c1.exclude_allergens == ["dairy"]

    # Adding second restaurant without replace_cart fails with CART_CONFLICT
    with pytest.raises(ServiceError) as conflict:
        await add_or_set_item(db_session, uid, dish_id=d2.id, quantity=1)
    assert conflict.value.code == "CART_CONFLICT"

    # Attempting replace_cart=True with a dairy dish MUST still be blocked by kept dairy exclusion!
    with pytest.raises(ServiceError) as dairy_block:
        await add_or_set_item(
            db_session, uid, dish_id=d2_dairy.id, quantity=1, replace_cart=True, max_total=900
        )
    assert dairy_block.value.code == "ALLERGEN_BLOCKED"

    # Attempting replace_cart=True with safe dish & looser max_total=900 MUST keep 300 and ["dairy"]!
    c2 = await add_or_set_item(
        db_session,
        uid,
        dish_id=d2.id,
        quantity=1,
        replace_cart=True,
        max_total=900,
    )
    assert c2.restaurant_id == d2.restaurant_id
    assert c2.max_total == 300
    assert c2.exclude_allergens == ["dairy"]


async def test_set_qty_2_then_0_clears_cart_and_limits_bumps_version(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    uid, _ = await _make_user(api_client, db_session, diet="veg", city="Bengaluru")
    c1 = await add_or_set_item(
        db_session, uid, dish_id="D0001", quantity=1, max_total=700, exclude_allergens=["soy"]
    )
    c2 = await add_or_set_item(db_session, uid, dish_id="D0001", quantity=2, mode="set")
    assert c2.total == 686
    assert c2.version == c1.version + 1

    c3 = await add_or_set_item(db_session, uid, dish_id="D0001", quantity=0, mode="set")
    assert c3.items == []
    assert c3.restaurant_id is None
    assert c3.max_total is None
    assert c3.exclude_allergens == []
    assert c3.version == c2.version + 1


async def test_max_total_tighten_only(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    uid, _ = await _make_user(api_client, db_session, diet="veg", city="Bengaluru")
    cheap = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.city == "Bengaluru",
            Restaurant.is_open.is_(True),
            Dish.veg_type == "veg",
            Dish.price <= 200,
        )
    )
    assert cheap is not None

    c1 = await add_or_set_item(db_session, uid, dish_id=cheap.id, quantity=1, max_total=300)
    assert c1.max_total == 300

    # Loosening to 900 keeps 300
    c2 = await add_or_set_item(
        db_session, uid, dish_id=cheap.id, quantity=1, mode="set", max_total=900
    )
    assert c2.max_total == 300

    # Tightening to 250 lowers cap to 250
    c3 = await add_or_set_item(
        db_session, uid, dish_id=cheap.id, quantity=1, mode="set", max_total=250
    )
    assert c3.max_total == 250

    # Exceeding cap raises BUDGET_EXCEEDED without mutating cart
    with pytest.raises(ServiceError) as exc:
        await add_or_set_item(db_session, uid, dish_id=cheap.id, quantity=5, mode="set")
    assert exc.value.code == "BUDGET_EXCEEDED"
    after = await get_cart(db_session, uid)
    assert after.items[0].quantity == 1


async def test_user_b_cannot_read_user_a_cart(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    uid_a, headers_a = await _make_user(api_client, db_session, diet="veg", city="Bengaluru")
    _, headers_b = await _make_user(api_client, db_session, diet="veg", city="Bengaluru")

    await add_or_set_item(db_session, uid_a, dish_id="D0001", quantity=1)
    assert (await api_client.get("/api/cart", headers=headers_a)).json()["total"] == 343
    cart_b = (await api_client.get("/api/cart", headers=headers_b)).json()
    assert cart_b["items"] == []
    assert cart_b["total"] == 0
