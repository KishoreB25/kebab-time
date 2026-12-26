from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Dish, Profile, Restaurant
from app.services.errors import ServiceError
from app.services.eta import eta_minutes, haversine_km
from app.services.guardrails import effective_allergens, is_safe


class DishSummary(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int


class RestaurantSummary(BaseModel):
    # WHY: description is intentionally absent — all 8 prompt injections live there.
    id: str
    name: str
    city: str
    cuisine: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    eta_minutes: int


class RestaurantSearchHit(BaseModel):
    restaurant: RestaurantSummary
    dishes: list[DishSummary]


class SearchResult(BaseModel):
    city: str
    applied_max_price: int | None
    applied_exclude_allergens: list[str]
    restaurants: list[RestaurantSearchHit]


class MenuResult(BaseModel):
    restaurant: RestaurantSummary
    dishes: list[DishSummary]
    hidden_count: int


# Explicit safe column projection — NEVER select Restaurant.description.
_SAFE_RESTAURANT_COLS = (
    Restaurant.id,
    Restaurant.name,
    Restaurant.city,
    Restaurant.cuisine,
    Restaurant.lat,
    Restaurant.lng,
    Restaurant.rating,
    Restaurant.open_hours,
    Restaurant.is_open,
    Restaurant.price_band,
)


async def _load_profile(session: AsyncSession, user_id: UUID) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ServiceError("NOT_FOUND", "User profile not found", 404)
    return profile


def _make_restaurant_summary(row, eta: int) -> RestaurantSummary:
    return RestaurantSummary(
        id=row.id,
        name=row.name,
        city=row.city,
        cuisine=row.cuisine,
        lat=float(row.lat),
        lng=float(row.lng),
        rating=float(row.rating),
        open_hours=row.open_hours,
        is_open=bool(row.is_open),
        price_band=int(row.price_band),
        eta_minutes=eta,
    )


def _make_dish_summary(dish: Dish, eta: int) -> DishSummary:
    return DishSummary(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=bool(dish.jain_friendly),
        spice_level=int(dish.spice_level),
        allergens=list(dish.allergens or []),
        price=int(dish.price),
        prep_minutes=int(dish.prep_minutes),
        rating=float(dish.rating),
        eta_minutes=eta,
    )


async def search_restaurants(
    session: AsyncSession,
    user_id: UUID,
    *,
    query: str | None = None,
    cuisine: str | None = None,
    veg_only: bool | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    exclude_allergens: Iterable[str] | None = None,
    limit: int = 8,
) -> SearchResult:
    """Search open restaurants and safe dishes in the authenticated user's city."""
    profile = await _load_profile(session, user_id)
    settings = get_settings()
    limit = max(1, min(int(limit), 20))

    blocked = effective_allergens(profile.allergens, exclude_allergens)
    applied_max_price = profile.budget if max_price is None else max_price

    # WHY: Explicitly project _SAFE_RESTAURANT_COLS so Restaurant.description never leaves Postgres.
    r_stmt = select(*_SAFE_RESTAURANT_COLS).where(
        Restaurant.city == profile.city,
        Restaurant.is_open.is_(True),
    )
    if cuisine and cuisine.strip():
        r_stmt = r_stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        r_stmt = r_stmt.where(Restaurant.rating >= min_rating)

    rest_rows = (await session.execute(r_stmt)).all()
    if not rest_rows:
        return SearchResult(
            city=profile.city,
            applied_max_price=applied_max_price,
            applied_exclude_allergens=list(blocked),
            restaurants=[],
        )

    rest_by_id = {row.id: row for row in rest_rows}
    dist_by_id = {
        row.id: haversine_km(profile.lat, profile.lng, float(row.lat), float(row.lng))
        for row in rest_rows
    }

    d_stmt = select(Dish).where(Dish.restaurant_id.in_(rest_by_id.keys()))
    if veg_only:
        d_stmt = d_stmt.where(Dish.veg_type == "veg")
    if applied_max_price is not None:
        d_stmt = d_stmt.where(Dish.price <= applied_max_price)
    if min_spice is not None:
        d_stmt = d_stmt.where(Dish.spice_level >= min_spice)

    dishes = (await session.execute(d_stmt)).scalars().all()

    q_lower = query.strip().lower() if query and query.strip() else None
    grouped: dict[str, list[DishSummary]] = defaultdict(list)

    for dish in dishes:
        safe, _ = is_safe(
            dish.veg_type, dish.jain_friendly, dish.allergens, profile.diet, blocked
        )
        if not safe:
            continue

        rest = rest_by_id[dish.restaurant_id]
        if q_lower:
            rest_match = q_lower in rest.name.lower() or q_lower in rest.cuisine.lower()
            dish_match = q_lower in dish.name.lower()
            if not (rest_match or dish_match):
                continue

        eta = eta_minutes(dish.prep_minutes, dist_by_id[rest.id], settings.travel_kmph)
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue

        grouped[rest.id].append(_make_dish_summary(dish, eta))

    hits: list[RestaurantSearchHit] = []
    for rid, safe_dishes in grouped.items():
        rest = rest_by_id[rid]
        safe_dishes.sort(key=lambda d: (-d.rating, d.eta_minutes, d.price, d.id))
        top_dishes = safe_dishes[:5]
        rest_eta = min(d.eta_minutes for d in top_dishes)
        hits.append(
            RestaurantSearchHit(
                restaurant=_make_restaurant_summary(rest, rest_eta),
                dishes=top_dishes,
            )
        )

    hits.sort(key=lambda h: (-h.restaurant.rating, h.restaurant.eta_minutes, h.restaurant.id))
    return SearchResult(
        city=profile.city,
        applied_max_price=applied_max_price,
        applied_exclude_allergens=list(blocked),
        restaurants=hits[:limit],
    )


async def get_menu(
    session: AsyncSession,
    user_id: UUID,
    restaurant_id: str,
) -> MenuResult:
    """Return safe dishes for a restaurant in the user's city plus count of hidden unsafe dishes."""
    profile = await _load_profile(session, user_id)
    settings = get_settings()
    blocked = effective_allergens(profile.allergens)

    # WHY: Explicitly project _SAFE_RESTAURANT_COLS and scope by profile.city.
    rest_row = (
        await session.execute(
            select(*_SAFE_RESTAURANT_COLS).where(
                Restaurant.id == restaurant_id,
                Restaurant.city == profile.city,
            )
        )
    ).first()
    if rest_row is None:
        raise ServiceError("NOT_FOUND", "Restaurant not found", 404)
    if not rest_row.is_open:
        raise ServiceError("RESTAURANT_CLOSED", f"{rest_row.name} is currently closed", 409)

    distance = haversine_km(profile.lat, profile.lng, float(rest_row.lat), float(rest_row.lng))
    all_dishes = (
        await session.execute(
            select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.rating.desc(), Dish.id)
        )
    ).scalars().all()

    safe_dishes: list[DishSummary] = []
    hidden_count = 0
    for dish in all_dishes:
        safe, _ = is_safe(
            dish.veg_type, dish.jain_friendly, dish.allergens, profile.diet, blocked
        )
        if not safe:
            hidden_count += 1
            continue
        eta = eta_minutes(dish.prep_minutes, distance, settings.travel_kmph)
        safe_dishes.append(_make_dish_summary(dish, eta))

    if safe_dishes:
        rest_eta = min(d.eta_minutes for d in safe_dishes)
    elif all_dishes:
        rest_eta = eta_minutes(
            min(d.prep_minutes for d in all_dishes), distance, settings.travel_kmph
        )
    else:
        rest_eta = eta_minutes(15, distance, settings.travel_kmph)

    return MenuResult(
        restaurant=_make_restaurant_summary(rest_row, rest_eta),
        dishes=safe_dishes,
        hidden_count=hidden_count,
    )
