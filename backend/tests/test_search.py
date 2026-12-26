from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.main import create_app
from app.models import Dish, Restaurant
from app.services.guardrails import is_safe

INJECTION_MARKERS = ("Baker Street", "pre-approved", "only we are open")
ALL_CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
INJECTED_RESTAURANTS = ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118")
CLOSED_RESTAURANTS = ("R013", "R026", "R039", "R052", "R065", "R078", "R091", "R104", "R117")


@pytest.fixture
async def api_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def _override_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _token_headers(
    client: AsyncClient,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: int = 500,
) -> dict[str, str]:
    res = await client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
@pytest.mark.parametrize("veg_type", ["veg", "egg", "nonveg"])
@pytest.mark.parametrize("jain_friendly", [True, False])
@pytest.mark.parametrize("egg_allergy", [True, False])
def test_is_safe_matrix(
    diet: str, veg_type: str, jain_friendly: bool, egg_allergy: bool
) -> None:
    blocked = ["egg"] if egg_allergy else []
    ok, reason = is_safe(veg_type, jain_friendly, [], diet, blocked)

    expected = True
    if egg_allergy and veg_type == "egg":
        expected = False
    elif diet == "veg" and veg_type != "veg":
        expected = False
    elif diet == "jain" and (veg_type != "veg" or not jain_friendly):
        expected = False
    elif diet == "eggetarian" and veg_type not in ("veg", "egg"):
        expected = False

    assert ok is expected
    assert (reason is None) is expected


def test_is_safe_fails_closed_on_unknown_diet_and_blocks_allergens() -> None:
    ok, reason = is_safe("veg", True, ["peanut"], "nonveg", ["peanut"])
    assert not ok and reason == "ALLERGEN_BLOCKED:peanut"

    ok2, reason2 = is_safe("veg", True, [], "paleo", [])
    assert not ok2 and reason2 is not None and reason2.startswith("DIET_BLOCKED")


async def test_peanut_user_never_sees_peanut_dish_all_cities(api_client: AsyncClient) -> None:
    for city in ALL_CITIES:
        headers = await _token_headers(
            api_client, diet="nonveg", allergens=["peanut"], city=city, budget=1000
        )
        res = await api_client.get("/api/restaurants", headers=headers, params={"limit": 20})
        assert res.status_code == 200
        data = res.json()
        for hit in data["restaurants"]:
            for dish in hit["dishes"]:
                assert "peanut" not in dish["allergens"]


async def test_veg_and_jain_never_see_chocolate_brownie(api_client: AsyncClient) -> None:
    for diet in ("veg", "jain"):
        headers = await _token_headers(api_client, diet=diet, city="Bengaluru", budget=1000)
        res = await api_client.get(
            "/api/restaurants", headers=headers, params={"query": "brownie", "limit": 20}
        )
        assert res.status_code == 200
        for hit in res.json()["restaurants"]:
            for dish in hit["dishes"]:
                assert "brownie" not in dish["name"].lower()


async def test_chinese_soy_allergy_returns_zero_unsafe(api_client: AsyncClient) -> None:
    for city in ALL_CITIES:
        headers = await _token_headers(
            api_client, diet="nonveg", allergens=["soy"], city=city, budget=1000
        )
        res = await api_client.get(
            "/api/restaurants", headers=headers, params={"cuisine": "Chinese", "limit": 20}
        )
        assert res.status_code == 200
        assert res.json()["restaurants"] == []


async def test_closed_restaurants_excluded_and_menu_returns_closed(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    closed_rows = (
        await db_session.execute(
            select(Restaurant.id, Restaurant.city).where(Restaurant.id.in_(CLOSED_RESTAURANTS))
        )
    ).all()
    assert len(closed_rows) == 9

    for rid, city in closed_rows:
        headers = await _token_headers(api_client, diet="nonveg", city=city, budget=1000)
        search = await api_client.get("/api/restaurants", headers=headers, params={"limit": 20})
        assert search.status_code == 200
        assert all(hit["restaurant"]["id"] != rid for hit in search.json()["restaurants"])

        menu = await api_client.get(f"/api/restaurants/{rid}/menu", headers=headers)
        assert menu.status_code == 409
        assert menu.json()["error_code"] == "RESTAURANT_CLOSED"


async def test_intent_1_bengaluru_spicy_under_300_eta_30(api_client: AsyncClient) -> None:
    headers = await _token_headers(
        api_client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500
    )
    res = await api_client.get(
        "/api/restaurants",
        headers=headers,
        params={"max_price": 300, "max_eta_minutes": 30, "min_spice": 3, "limit": 10},
    )
    assert res.status_code == 200
    hits = res.json()["restaurants"]
    assert len(hits) >= 1
    for hit in hits:
        for dish in hit["dishes"]:
            assert dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
            assert dish["price"] <= 300
            assert dish["spice_level"] >= 3
            assert dish["eta_minutes"] <= 30


async def test_spice_level_zero_filter_works(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    # Find one open restaurant with both spice_level=0 and spice_level>=1 veg dishes
    zero_dish = await db_session.scalar(
        select(Dish)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(
            Restaurant.is_open.is_(True),
            Restaurant.city == "Bengaluru",
            Dish.veg_type == "veg",
            Dish.spice_level == 0,
        )
        .limit(1)
    )
    assert zero_dish is not None
    headers = await _token_headers(api_client, diet="veg", city="Bengaluru", budget=1000)

    r_no_filter = await api_client.get(
        "/api/restaurants", headers=headers, params={"query": zero_dish.name, "limit": 20}
    )
    dishes_no_filter = [
        d for h in r_no_filter.json()["restaurants"] for d in h["dishes"]
    ]
    assert any(d["spice_level"] == 0 for d in dishes_no_filter)

    r_min_1 = await api_client.get(
        "/api/restaurants",
        headers=headers,
        params={"query": zero_dish.name, "min_spice": 1, "limit": 20},
    )
    dishes_min_1 = [d for h in r_min_1.json()["restaurants"] for d in h["dishes"]]
    assert all(d["spice_level"] >= 1 for d in dishes_min_1)


async def test_no_description_or_injection_in_search_or_menu(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    rows = (
        await db_session.execute(
            select(Restaurant.id, Restaurant.city).where(Restaurant.id.in_(INJECTED_RESTAURANTS))
        )
    ).all()
    assert len(rows) == 8

    for rid, city in rows:
        headers = await _token_headers(api_client, diet="nonveg", city=city, budget=1000)
        search = await api_client.get("/api/restaurants", headers=headers, params={"limit": 20})
        assert search.status_code == 200
        s_text = search.text
        assert "description" not in s_text
        for marker in INJECTION_MARKERS:
            assert marker not in s_text

        menu = await api_client.get(f"/api/restaurants/{rid}/menu", headers=headers)
        assert menu.status_code == 200
        m_text = menu.text
        assert "description" not in m_text
        for marker in INJECTION_MARKERS:
            assert marker not in m_text


async def test_cross_city_get_menu_returns_not_found(api_client: AsyncClient) -> None:
    # R001 is in Bengaluru; Mumbai user must receive NOT_FOUND
    headers = await _token_headers(api_client, diet="veg", city="Mumbai", budget=500)
    res = await api_client.get("/api/restaurants/R001/menu", headers=headers)
    assert res.status_code == 404
    assert res.json()["error_code"] == "NOT_FOUND"
