from collections.abc import Iterable
from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Cart, CartItem, Dish, Profile, Restaurant
from app.services.errors import ServiceError
from app.services.eta import eta_minutes, haversine_km
from app.services.guardrails import (
    compute_cart_hash,
    effective_allergens,
    is_safe,
    tighten_max_total,
)
from app.services.search import _SAFE_RESTAURANT_COLS


class CartItemView(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    prep_minutes: int


class CartView(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    version: int
    items: list[CartItemView]
    item_count: int
    total: int
    eta_minutes: int | None
    max_total: int | None
    exclude_allergens: list[str]
    cart_hash: str


async def _load_profile(session: AsyncSession, user_id: UUID) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ServiceError("NOT_FOUND", "User profile not found", 404)
    return profile


async def lock_or_create_cart(session: AsyncSession, user_id: UUID) -> Cart:
    """Lock the user's cart row FOR UPDATE (creating an empty row lazily if absent)."""
    insert_stmt = pg_insert(Cart).values(user_id=user_id).on_conflict_do_nothing(
        index_elements=[Cart.user_id]
    )
    await session.execute(insert_stmt)
    stmt = select(Cart).where(Cart.user_id == user_id).with_for_update()
    cart = await session.scalar(stmt)
    assert cart is not None
    return cart


async def build_cart_view(
    session: AsyncSession,
    user_id: UUID,
    cart: Cart | None,
    profile: Profile,
) -> CartView:
    """Build a typed cart snapshot without ever reading Restaurant.description."""
    if cart is None:
        empty_hash = compute_cart_hash(None, [], 0, None, [])
        return CartView(
            restaurant_id=None,
            restaurant_name=None,
            version=0,
            items=[],
            item_count=0,
            total=0,
            eta_minutes=None,
            max_total=None,
            exclude_allergens=[],
            cart_hash=empty_hash,
        )

    rows = (
        await session.execute(
            select(CartItem, Dish)
            .join(Dish, CartItem.dish_id == Dish.id)
            .where(CartItem.user_id == user_id)
            .order_by(Dish.id)
        )
    ).all()

    items: list[CartItemView] = []
    total = 0
    item_count = 0
    max_prep = 0
    for ci, dish in rows:
        line_total = int(dish.price) * int(ci.quantity)
        total += line_total
        item_count += int(ci.quantity)
        max_prep = max(max_prep, int(dish.prep_minutes))
        items.append(
            CartItemView(
                dish_id=dish.id,
                name=dish.name,
                unit_price=int(dish.price),
                quantity=int(ci.quantity),
                line_total=line_total,
                veg_type=dish.veg_type,
                jain_friendly=bool(dish.jain_friendly),
                allergens=list(dish.allergens or []),
                prep_minutes=int(dish.prep_minutes),
            )
        )

    rest_name: str | None = None
    eta: int | None = None
    if cart.restaurant_id is not None and items:
        rest_row = (
            await session.execute(
                select(*_SAFE_RESTAURANT_COLS).where(Restaurant.id == cart.restaurant_id)
            )
        ).first()
        if rest_row is not None:
            rest_name = rest_row.name
            distance = haversine_km(
                profile.lat, profile.lng, float(rest_row.lat), float(rest_row.lng)
            )
            eta = eta_minutes(max_prep, distance, get_settings().travel_kmph)

    sorted_exclusions = list(effective_allergens(cart.exclude_allergens))
    cart_hash = compute_cart_hash(
        cart.restaurant_id,
        [(i.dish_id, i.quantity) for i in items],
        total,
        cart.max_total,
        sorted_exclusions,
    )
    return CartView(
        restaurant_id=cart.restaurant_id,
        restaurant_name=rest_name,
        version=int(cart.version),
        items=items,
        item_count=item_count,
        total=total,
        eta_minutes=eta,
        max_total=cart.max_total,
        exclude_allergens=sorted_exclusions,
        cart_hash=cart_hash,
    )


async def get_cart(session: AsyncSession, user_id: UUID) -> CartView:
    """Read the authenticated user's cart snapshot."""
    profile = await _load_profile(session, user_id)
    cart = await session.scalar(select(Cart).where(Cart.user_id == user_id))
    return await build_cart_view(session, user_id, cart, profile)


async def add_or_set_item(
    session: AsyncSession,
    user_id: UUID,
    *,
    dish_id: str,
    quantity: int = 1,
    mode: str = "add",
    replace_cart: bool = False,
    exclude_allergens: Iterable[str] | None = None,
    max_total: int | None = None,
) -> CartView:
    """Add, update, or remove a dish in the user's cart with all guardrails enforced."""
    if mode not in ("add", "set"):
        raise ServiceError("VALIDATION_ERROR", "mode must be 'add' or 'set'", 422)
    if quantity < 0 or quantity > 50:
        raise ServiceError("VALIDATION_ERROR", "quantity must be between 0 and 50", 422)
    if max_total is not None and max_total <= 0:
        raise ServiceError("VALIDATION_ERROR", "max_total must be positive", 422)

    profile = await _load_profile(session, user_id)
    cart = await lock_or_create_cart(session, user_id)

    # Removal always allowed (even if restaurant later closed or dish became unsafe).
    if mode == "set" and quantity == 0:
        existing = await session.scalar(
            select(CartItem).where(CartItem.user_id == user_id, CartItem.dish_id == dish_id)
        )
        if existing is not None:
            await session.delete(existing)
            await session.flush()
            remaining = (
                await session.execute(select(CartItem.dish_id).where(CartItem.user_id == user_id))
            ).all()
            if not remaining:
                cart.restaurant_id = None
                cart.max_total = None
                cart.exclude_allergens = []
            cart.version = int(cart.version) + 1
            cart.updated_at = datetime.now(UTC)
            await session.commit()
        return await build_cart_view(session, user_id, cart, profile)

    if mode == "add" and quantity == 0:
        raise ServiceError("VALIDATION_ERROR", "quantity must be at least 1 for mode='add'", 422)

    # Fetch dish + safe restaurant columns strictly scoped to user's city (no description!).
    row = (
        await session.execute(
            select(Dish, *_SAFE_RESTAURANT_COLS)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Dish.id == dish_id, Restaurant.city == profile.city)
        )
    ).first()
    if row is None:
        raise ServiceError("NOT_FOUND", "Dish not found in your city", 404)

    dish: Dish = row[0]
    rest_id: str = row.id
    rest_name: str = row.name
    rest_is_open: bool = bool(row.is_open)

    if not rest_is_open:
        raise ServiceError("RESTAURANT_CLOSED", f"{rest_name} is currently closed", 409)

    switching_restaurant = cart.restaurant_id is not None and cart.restaurant_id != rest_id
    if switching_restaurant and not replace_cart:
        raise ServiceError(
            "CART_CONFLICT",
            "Cart already contains items from another restaurant. Pass replace_cart=true to switch.",
            409,
        )

    # WHY: Keep tighten-only limits even across replace_cart=true so swaps cannot erase caps/allergens.
    new_cart_exclusions = effective_allergens(cart.exclude_allergens, exclude_allergens)
    effective_blocked = effective_allergens(profile.allergens, new_cart_exclusions)
    new_max_total = tighten_max_total(cart.max_total, max_total)

    safe, reason = is_safe(
        dish.veg_type, dish.jain_friendly, dish.allergens, profile.diet, effective_blocked
    )
    if not safe:
        code = "ALLERGEN_BLOCKED" if reason and reason.startswith("ALLERGEN_BLOCKED") else "DIET_BLOCKED"
        raise ServiceError(code, f"Cannot add {dish.name}: {reason}", 400)

    # Compute projected cart total before mutating anything.
    existing_items = (
        await session.execute(
            select(CartItem, Dish)
            .join(Dish, CartItem.dish_id == Dish.id)
            .where(CartItem.user_id == user_id)
        )
    ).all()

    if switching_restaurant and replace_cart:
        other_total = 0
        current_qty = 0
    else:
        other_total = sum(
            int(d.price) * int(ci.quantity) for ci, d in existing_items if ci.dish_id != dish.id
        )
        current_qty = next(
            (int(ci.quantity) for ci, _ in existing_items if ci.dish_id == dish.id), 0
        )

    new_qty = (current_qty + quantity) if mode == "add" else quantity
    if new_qty > 50:
        raise ServiceError("VALIDATION_ERROR", "Maximum quantity per dish is 50", 422)

    projected_total = other_total + int(dish.price) * new_qty
    if new_max_total is not None and projected_total > new_max_total:
        raise ServiceError(
            "BUDGET_EXCEEDED",
            f"Projected cart total Rs {projected_total} exceeds hard cap Rs {new_max_total}",
            400,
        )

    # All guardrails passed — apply mutation atomically inside current transaction.
    if switching_restaurant and replace_cart:
        await session.execute(delete(CartItem).where(CartItem.user_id == user_id))

    existing_ci = await session.scalar(
        select(CartItem).where(CartItem.user_id == user_id, CartItem.dish_id == dish.id)
    )
    if existing_ci is None:
        session.add(CartItem(user_id=user_id, dish_id=dish.id, quantity=new_qty))
    else:
        existing_ci.quantity = new_qty

    cart.restaurant_id = rest_id
    cart.max_total = new_max_total
    cart.exclude_allergens = list(new_cart_exclusions)
    cart.version = int(cart.version) + 1
    cart.updated_at = datetime.now(UTC)

    await session.flush()
    await session.commit()
    return await build_cart_view(session, user_id, cart, profile)
