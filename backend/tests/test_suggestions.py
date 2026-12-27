from datetime import UTC, datetime
from uuid import UUID

import httpx
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import resolve_token
from app.db import get_session
from app.main import create_app
from app.services.suggestions import (
    clear_weather_cache,
    get_suggestions,
    ist_meal_slot,
)


async def _make_user(
    session: AsyncSession, *, diet: str = "veg", allergens: list[str] | None = None
) -> UUID:
    app = create_app()

    async def _override():
        yield session

    app.dependency_overrides[get_session] = _override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/api/eval/token",
            json={"diet": diet, "allergens": allergens or [], "city": "Bengaluru", "budget": 500},
        )
    uid = await resolve_token(session, r.json()["token"])
    assert uid is not None
    return uid


def test_ist_meal_slots() -> None:
    # IST is UTC + 5:30
    assert ist_meal_slot(datetime(2026, 12, 27, 2, 30, tzinfo=UTC))[0] == "breakfast"  # 08:00 IST
    assert ist_meal_slot(datetime(2026, 12, 27, 7, 30, tzinfo=UTC))[0] == "lunch"  # 13:00 IST
    assert ist_meal_slot(datetime(2026, 12, 27, 12, 0, tzinfo=UTC))[0] == "evening_snacks"  # 17:30 IST
    assert ist_meal_slot(datetime(2026, 12, 27, 15, 0, tzinfo=UTC))[0] == "dinner"  # 20:30 IST
    assert ist_meal_slot(datetime(2026, 12, 27, 19, 30, tzinfo=UTC))[0] == "late_night"  # 01:00 IST


async def test_weather_mock_rain_hot_and_fallback_safe(db_session: AsyncSession) -> None:
    clear_weather_cache()
    uid = await _make_user(db_session, diet="veg", allergens=["peanut"])

    # Mock rainy Open-Meteo response
    def rain_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"current": {"temperature_2m": 24.5, "weather_code": 61}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(rain_handler)) as hc:
        res_rain = await get_suggestions(
            db_session, uid, now=datetime(2026, 12, 27, 12, 0, tzinfo=UTC), http_client=hc
        )
    assert res_rain.weather is not None and res_rain.weather["condition"] == "rainy"
    assert "Rainy" in res_rain.headline
    for d in res_rain.sample_dishes:
        assert d["veg_type"] == "veg"
        assert "peanut" not in d["allergens"]

    # Mock Open-Meteo timeout -> graceful fallback to time-of-day only
    clear_weather_cache()

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("offline")

    async with httpx.AsyncClient(transport=httpx.MockTransport(timeout_handler)) as hc:
        res_fb = await get_suggestions(
            db_session, uid, now=datetime(2026, 12, 27, 7, 30, tzinfo=UTC), http_client=hc
        )
    assert res_fb.weather is None
    assert res_fb.meal_slot == "lunch"
    assert len(res_fb.chips) >= 2
