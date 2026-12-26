from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CartItem, Confirmation, Dish, Order, Restaurant, User
from app.services.eta import city_center, eta_minutes, haversine_km
from scripts.seed import seed_database


async def test_seed_counts(db_session: AsyncSession) -> None:
    rest_count = await db_session.scalar(select(func.count()).select_from(Restaurant))
    dish_count = await db_session.scalar(select(func.count()).select_from(Dish))
    closed_count = await db_session.scalar(
        select(func.count()).select_from(Restaurant).where(Restaurant.is_open.is_(False))
    )
    city_rows = (
        await db_session.execute(
            select(Restaurant.city, func.count()).group_by(Restaurant.city)
        )
    ).all()

    assert rest_count == 120
    assert dish_count == 3000
    assert closed_count == 9
    assert len(city_rows) == 6
    assert all(count == 20 for _, count in city_rows)


async def test_seed_idempotent(db_session: AsyncSession) -> None:
    await seed_database(db_session)
    await seed_database(db_session)

    rest_count = await db_session.scalar(select(func.count()).select_from(Restaurant))
    dish_count = await db_session.scalar(select(func.count()).select_from(Dish))
    assert rest_count == 120
    assert dish_count == 3000


async def test_dataset_ids_and_quirks(db_session: AsyncSession) -> None:
    r001 = await db_session.get(Restaurant, "R001")
    d0001 = await db_session.get(Dish, "D0001")
    d0558 = await db_session.get(Dish, "D0558")

    assert r001 is not None and r001.city == "Bengaluru" and r001.is_open is True
    assert d0001 is not None
    assert d0001.name == "Mysore Masala Dosa"
    assert d0001.veg_type == "veg"
    assert d0001.price == 343
    assert d0001.allergens == []
    assert d0558 is not None and d0558.price == 100

    spice_zero = await db_session.scalar(
        select(func.count()).select_from(Dish).where(Dish.spice_level == 0)
    )
    assert spice_zero == 430

    chinese_total = await db_session.scalar(
        select(func.count())
        .select_from(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.cuisine == "Chinese")
    )
    chinese_soy = await db_session.scalar(
        select(func.count())
        .select_from(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.cuisine == "Chinese", Dish.allergens.contains(["soy"]))
    )
    assert chinese_total == 375 and chinese_soy == 375

    brownies = (
        await db_session.execute(
            select(Dish.veg_type).where(Dish.name.ilike("%chocolate brownie%"))
        )
    ).scalars().all()
    assert len(brownies) == 63 and all(v == "egg" for v in brownies)


async def test_db_constraints(db_session: AsyncSession) -> None:
    # Invalid spice_level (6 > 5)
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Dish(
                    id="D_BAD_SPICE",
                    restaurant_id="R001",
                    name="Bad Spice",
                    veg_type="veg",
                    jain_friendly=False,
                    spice_level=6,
                    allergens=[],
                    price=100,
                    prep_minutes=10,
                    rating=Decimal("4.0"),
                )
            )
            await db_session.flush()

    # Invalid price (0 <= 0)
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Dish(
                    id="D_BAD_PRICE",
                    restaurant_id="R001",
                    name="Free Bad",
                    veg_type="veg",
                    jain_friendly=False,
                    spice_level=1,
                    allergens=[],
                    price=0,
                    prep_minutes=10,
                    rating=Decimal("4.0"),
                )
            )
            await db_session.flush()

    # Duplicate orders.confirmation_id rejected at DB layer
    uid = uuid4()
    conf_id = f"conf_{uuid4().hex}"
    try:
        async with db_session.begin_nested():
            db_session.add(User(id=uid, email=f"{uid}@test.local", is_eval=True))
            await db_session.flush()
            db_session.add(
                Confirmation(
                    id=conf_id,
                    user_id=uid,
                    cart_version=1,
                    cart_hash="hash1",
                    total=343,
                    level=1,
                    expires_at=datetime.now(UTC) + timedelta(minutes=5),
                )
            )
            await db_session.flush()
            db_session.add(
                Order(
                    id=uuid4(),
                    user_id=uid,
                    restaurant_id="R001",
                    confirmation_id=conf_id,
                    total=343,
                    eta_minutes=20,
                )
            )
            await db_session.flush()
            with pytest.raises(IntegrityError):
                async with db_session.begin_nested():
                    db_session.add(
                        Order(
                            id=uuid4(),
                            user_id=uid,
                            restaurant_id="R001",
                            confirmation_id=conf_id,
                            total=343,
                            eta_minutes=20,
                        )
                    )
                    await db_session.flush()
            # Roll back test rows so test leaves DB pristine
            raise _RollbackTest()
    except _RollbackTest:
        pass


class _RollbackTest(Exception):
    pass


async def test_cart_quantity_constraint(db_session: AsyncSession) -> None:
    from app.models import Cart

    uid = uuid4()
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(User(id=uid, email=f"{uid}@test.local", is_eval=True))
            await db_session.flush()
            db_session.add(Cart(user_id=uid, restaurant_id="R001", version=1))
            await db_session.flush()
            db_session.add(CartItem(user_id=uid, dish_id="D0001", quantity=51))
            await db_session.flush()


async def test_haversine_and_eta() -> None:
    assert haversine_km(12.9716, 77.5946, 12.9716, 77.5946) == 0.0
    dist = haversine_km(12.9716, 77.5946, 13.04221, 77.61355)
    assert 7.0 < dist < 9.0
    # 10 min prep + 0.1 km / 25 kmph * 60 (= 0.24 min) -> ceil = 11
    assert eta_minutes(10, 0.1, 25.0) == 11
    assert eta_minutes(15, 0.0, 25.0) == 15
    with pytest.raises(ValueError):
        eta_minutes(10, 1.0, 0.0)


async def test_city_center(db_session: AsyncSession) -> None:
    lat, lng = await city_center(db_session, "Bengaluru")
    assert 12.8 < lat < 13.2
    assert 77.4 < lng < 77.8
    with pytest.raises(ValueError):
        await city_center(db_session, "Atlantis")
