import math

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Restaurant

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two WGS84 points in kilometers."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, a)))


def eta_minutes(max_prep_minutes: int, distance_km: float, travel_kmph: float = 25.0) -> int:
    """Compute delivery ETA rounded up to whole minutes."""
    if travel_kmph <= 0:
        raise ValueError("travel_kmph must be positive")
    return math.ceil(max_prep_minutes + (distance_km / travel_kmph) * 60.0)


async def city_center(session: AsyncSession, city: str) -> tuple[float, float]:
    """Mean latitude and longitude across all seeded restaurants in a city."""
    stmt = select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(Restaurant.city == city)
    row = (await session.execute(stmt)).one()
    avg_lat, avg_lng = row[0], row[1]
    if avg_lat is None or avg_lng is None:
        raise ValueError(f"Unknown city or unseeded restaurants: {city}")
    return (float(avg_lat), float(avg_lng))
