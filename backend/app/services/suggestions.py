"""Bonus 11B: Time-of-day (Asia/Kolkata) + live Open-Meteo weather suggestions.

Every suggested dish is filtered through is_safe() and is_open=True.
Falls back cleanly to time-of-day only when weather API is disabled or unreachable.
"""

import time
from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Profile
from app.services.errors import ServiceError
from app.services.search import search_restaurants

IST = ZoneInfo("Asia/Kolkata")
WEATHER_CACHE_TTL_S = 600.0

# Simple in-memory cache per city: {city: (expires_monotonic, weather_dict)}
_weather_cache: dict[str, tuple[float, dict | None]] = {}


class SuggestionResponse(BaseModel):
    city: str
    meal_slot: str
    ist_hour: int
    weather: dict | None
    headline: str
    chips: list[str]
    sample_dishes: list[dict]


def clear_weather_cache() -> None:
    _weather_cache.clear()


def ist_meal_slot(now: datetime | None = None) -> tuple[str, int]:
    """Classify Asia/Kolkata time into a meal slot."""
    dt = (now or datetime.now(UTC)).astimezone(IST)
    minutes = dt.hour * 60 + dt.minute
    if 360 <= minutes < 660:  # 06:00 - 10:59
        return "breakfast", dt.hour
    if 660 <= minutes < 960:  # 11:00 - 15:59
        return "lunch", dt.hour
    if 960 <= minutes < 1170:  # 16:00 - 19:29
        return "evening_snacks", dt.hour
    if 1170 <= minutes < 1380:  # 19:30 - 22:59
        return "dinner", dt.hour
    return "late_night", dt.hour


def _weather_label(temp_c: float | None, weather_code: int | None) -> str:
    if weather_code is not None and (
        51 <= weather_code <= 67 or 80 <= weather_code <= 99
    ):
        return "rainy"
    if temp_c is not None and temp_c >= 32.0:
        return "hot"
    if temp_c is not None and temp_c <= 22.0:
        return "cool"
    return "pleasant"


async def fetch_city_weather(
    city: str, lat: float, lng: float, *, http_client: httpx.AsyncClient | None = None
) -> dict | None:
    """Fetch current weather from Open-Meteo (zero API key, 3s timeout, cached)."""
    if not get_settings().weather_enabled:
        return None

    now_mono = time.monotonic()
    cached = _weather_cache.get(city)
    if cached and cached[0] > now_mono:
        return cached[1]

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lng}&current=temperature_2m,weather_code"
    )
    try:
        if http_client is not None:
            resp = await http_client.get(url, timeout=3.0)
        else:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(url)
        resp.raise_for_status()
        cur = resp.json().get("current") or {}
        temp_c = cur.get("temperature_2m")
        code = cur.get("weather_code")
        weather = {
            "temp_c": float(temp_c) if temp_c is not None else None,
            "weather_code": int(code) if code is not None else None,
            "condition": _weather_label(
                float(temp_c) if temp_c is not None else None,
                int(code) if code is not None else None,
            ),
        }
    except Exception:
        weather = None

    _weather_cache[city] = (now_mono + WEATHER_CACHE_TTL_S, weather)
    return weather


def _build_chips(meal_slot: str, condition: str | None, diet: str) -> tuple[str, list[str]]:
    slot_label = meal_slot.replace("_", " ")
    if condition == "rainy":
        headline = f"Rainy {slot_label} cravings"
        base = ["Something hot & spicy under ₹300", "Warm comfort meal under ₹350"]
    elif condition == "hot":
        headline = f"Cool picks for a warm {slot_label}"
        base = ["Light healthy meal under ₹300", "Quick dessert under ₹200"]
    elif condition == "cool":
        headline = f"Cozy {slot_label} picks"
        base = ["Spicy dinner under ₹350", "Quick hot meal in 25 min"]
    else:
        headline = f"Smart picks for {slot_label}"
        base = {
            "breakfast": ["Light breakfast under ₹250", "Quick South Indian in 20 min"],
            "lunch": ["Quick lunch under ₹300", "High-rated meal under ₹350"],
            "evening_snacks": ["Crispy snack under ₹200", "Spicy street food under ₹250"],
            "dinner": ["Something spicy under ₹350", "Comfort dinner under ₹400"],
            "late_night": ["Fast late-night bite under ₹300", "Something warm under ₹250"],
        }.get(meal_slot, ["Something spicy under ₹300"])

    if diet == "jain":
        base.append("Jain gluten-free lunch")
    else:
        base.append("Fastest delivery in 25 min")
    return headline, base[:4]


async def get_suggestions(
    session: AsyncSession,
    user_id: UUID,
    *,
    now: datetime | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> SuggestionResponse:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ServiceError("NOT_FOUND", "User profile not found", 404)

    slot, hour = ist_meal_slot(now)
    weather = await fetch_city_weather(
        profile.city, profile.lat, profile.lng, http_client=http_client
    )
    condition = weather["condition"] if weather else None
    headline, chips = _build_chips(slot, condition, profile.diet)

    # Pull up to 3 genuinely safe open dish previews matching the user's profile.
    min_spice = 3 if condition in ("rainy", "cool") else None
    hits = await search_restaurants(
        session, user_id, min_spice=min_spice, max_price=profile.budget, limit=3
    )
    sample_dishes: list[dict] = []
    for hit in hits.restaurants:
        if hit.dishes:
            d = hit.dishes[0]
            sample_dishes.append(
                {
                    "dish_id": d.id,
                    "name": d.name,
                    "restaurant_name": hit.restaurant.name,
                    "price": d.price,
                    "eta_minutes": d.eta_minutes,
                    "veg_type": d.veg_type,
                    "allergens": d.allergens,
                }
            )

    return SuggestionResponse(
        city=profile.city,
        meal_slot=slot,
        ist_hour=hour,
        weather=weather,
        headline=headline,
        chips=chips,
        sample_dishes=sample_dishes[:3],
    )
