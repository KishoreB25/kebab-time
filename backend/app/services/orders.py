import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import CartItem, Confirmation, Order, OrderItem, Profile, Restaurant
from app.services.cart import CartItemView, build_cart_view, lock_or_create_cart
from app.services.errors import ServiceError
from app.services.guardrails import effective_allergens, is_safe, tighten_max_total
from app.services.search import _SAFE_RESTAURANT_COLS

ORDER_STATUSES = (
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
)
CANCELLABLE_STATUSES = ("PLACED", "ACCEPTED")
LARGE_ORDER_THRESHOLD = 2000


class PreviewResult(BaseModel):
    confirmation_id: str
    level: int
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemView]
    total: int
    eta_minutes: int
    address: str
    warnings: list[str]
    expires_at: datetime


class PlaceOrderResult(BaseModel):
    status: str  # "PLACED" or "NEEDS_SECOND_CONFIRMATION"
    order_id: UUID | None = None
    confirmation_id: str | None = None
    level: int
    total: int
    eta_minutes: int
    placed_at: datetime | None = None
    expires_at: datetime | None = None
    message: str


class OrderItemView(BaseModel):
    dish_id: str
    name: str
    unit_price: int
    quantity: int
    line_total: int


class OrderView(BaseModel):
    id: UUID
    restaurant_id: str
    restaurant_name: str
    status: str
    total: int
    eta_minutes: int
    placed_at: datetime
    cancelled_at: datetime | None
    items: list[OrderItemView]


def _utc_now(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(UTC)


def derive_status(
    placed_at: datetime,
    cancelled_at: datetime | None,
    *,
    now: datetime | None = None,
    sim_step_seconds: int | None = None,
) -> str:
    """Compute order lifecycle state from timestamps (no background worker needed)."""
    if cancelled_at is not None:
        return "CANCELLED"
    current = _utc_now(now)
    step_s = sim_step_seconds if sim_step_seconds is not None else get_settings().sim_step_seconds
    elapsed = max(0.0, (current - placed_at).total_seconds())
    index = min(len(ORDER_STATUSES) - 1, int(elapsed // max(1, step_s)))
    return ORDER_STATUSES[index]


async def _load_profile(session: AsyncSession, user_id: UUID) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ServiceError("NOT_FOUND", "User profile not found", 404)
    return profile


async def _recheck_cart_guardrails(
    session: AsyncSession,
    restaurant_id: str,
    items: list[CartItemView],
    total: int,
    max_total: int | None,
    cart_exclusions: list[str],
    profile: Profile,
) -> str:
    """Re-verify open state, safety against current profile, and hard cap. Returns restaurant name."""
    # WHY: Explicitly project _SAFE_RESTAURANT_COLS — never read description.
    rest_row = (
        await session.execute(
            select(*_SAFE_RESTAURANT_COLS).where(Restaurant.id == restaurant_id)
        )
    ).first()
    if rest_row is None:
        raise ServiceError("NOT_FOUND", "Restaurant not found", 404)
    if not rest_row.is_open:
        raise ServiceError("RESTAURANT_CLOSED", f"{rest_row.name} is currently closed", 409)

    blocked = effective_allergens(profile.allergens, cart_exclusions)
    for item in items:
        safe, reason = is_safe(
            item.veg_type, item.jain_friendly, item.allergens, profile.diet, blocked
        )
        if not safe:
            code = (
                "ALLERGEN_BLOCKED"
                if reason and reason.startswith("ALLERGEN_BLOCKED")
                else "DIET_BLOCKED"
            )
            raise ServiceError(code, f"Cart item '{item.name}' blocked: {reason}", 400)

    if max_total is not None and total > max_total:
        raise ServiceError(
            "BUDGET_EXCEEDED",
            f"Cart total Rs {total} exceeds hard cap Rs {max_total}",
            400,
        )

    return str(rest_row.name)


async def preview_order(
    session: AsyncSession,
    user_id: UUID,
    *,
    max_total: int | None = None,
    now: datetime | None = None,
) -> PreviewResult:
    """Snapshot the user's cart, re-check all guardrails, and issue a level-1 confirmation id."""
    if max_total is not None and max_total <= 0:
        raise ServiceError("VALIDATION_ERROR", "max_total must be positive", 422)

    current = _utc_now(now)
    profile = await _load_profile(session, user_id)
    cart = await lock_or_create_cart(session, user_id)

    view = await build_cart_view(session, user_id, cart, profile)
    if not view.items or view.restaurant_id is None:
        raise ServiceError("CART_EMPTY", "Your cart is empty", 400)

    tightened = tighten_max_total(cart.max_total, max_total)

    # Validate guardrails with the tightened cap BEFORE mutating cart state so failed previews stay clean.
    rest_name = await _recheck_cart_guardrails(
        session,
        view.restaurant_id,
        view.items,
        view.total,
        tightened,
        view.exclude_allergens,
        profile,
    )

    if tightened != cart.max_total:
        cart.max_total = tightened
        # WHY: Tightening a cap alters cart_hash; bump version so older previews cannot be reused.
        cart.version = int(cart.version) + 1
        cart.updated_at = current
        await session.flush()
        view = await build_cart_view(session, user_id, cart, profile)

    warnings: list[str] = []
    if view.total > profile.budget:
        warnings.append("OVER_PROFILE_BUDGET")
    if view.total > LARGE_ORDER_THRESHOLD:
        warnings.append("LARGE_ORDER")

    ttl = timedelta(seconds=get_settings().confirm_ttl_seconds)
    conf_id = secrets.token_urlsafe(24)
    expires_at = current + ttl

    session.add(
        Confirmation(
            id=conf_id,
            user_id=user_id,
            cart_version=view.version,
            cart_hash=view.cart_hash,
            total=view.total,
            level=1,
            parent_id=None,
            created_at=current,
            expires_at=expires_at,
            used_at=None,
        )
    )
    await session.commit()

    return PreviewResult(
        confirmation_id=conf_id,
        level=1,
        restaurant_id=view.restaurant_id,
        restaurant_name=rest_name,
        items=view.items,
        total=view.total,
        eta_minutes=view.eta_minutes or 0,
        address=profile.address or f"{profile.city} Center",
        warnings=warnings,
        expires_at=expires_at,
    )


async def place_order(
    session: AsyncSession,
    user_id: UUID,
    confirmation_id: str,
    *,
    now: datetime | None = None,
) -> PlaceOrderResult:
    """Place an order only with a valid, unexpired, unused confirmation id bound to the exact cart."""
    if not confirmation_id or not confirmation_id.strip():
        raise ServiceError("CONFIRMATION_INVALID", "A valid confirmation_id is required", 400)

    current = _utc_now(now)
    profile = await _load_profile(session, user_id)

    # WHY: Serialize concurrent place_order calls for this user inside one DB transaction.
    cart = await lock_or_create_cart(session, user_id)

    conf = await session.scalar(
        select(Confirmation).where(
            Confirmation.id == confirmation_id.strip(),
            Confirmation.user_id == user_id,
        )
    )
    if conf is None:
        # WHY: Same error whether id is random or belongs to another user (prevents enumeration).
        raise ServiceError("CONFIRMATION_INVALID", "Invalid confirmation id", 400)
    if conf.used_at is not None:
        raise ServiceError("CONFIRMATION_INVALID", "Confirmation id has already been used", 400)
    if conf.expires_at <= current:
        raise ServiceError(
            "CONFIRMATION_EXPIRED", "Confirmation id has expired; preview again", 400
        )

    view = await build_cart_view(session, user_id, cart, profile)
    if not view.items or view.restaurant_id is None:
        raise ServiceError("CART_EMPTY", "Your cart is empty", 400)

    if (
        conf.cart_version != view.version
        or conf.cart_hash != view.cart_hash
        or conf.total != view.total
    ):
        raise ServiceError(
            "CONFIRMATION_INVALID",
            "Cart changed after preview; call preview_order again",
            400,
        )

    # Re-check safety & open state in case profile or restaurant changed since preview_order.
    await _recheck_cart_guardrails(
        session,
        view.restaurant_id,
        view.items,
        view.total,
        view.max_total,
        view.exclude_allergens,
        profile,
    )

    # Defense-in-depth for large orders (> Rs 2,000): require level-1 -> consumed -> level-2.
    if view.total > LARGE_ORDER_THRESHOLD:
        if conf.level == 1:
            consumed = (
                await session.execute(
                    update(Confirmation)
                    .where(
                        Confirmation.id == conf.id,
                        Confirmation.user_id == user_id,
                        Confirmation.used_at.is_(None),
                        Confirmation.expires_at > current,
                    )
                    .values(used_at=current)
                    .returning(Confirmation.id)
                )
            ).first()
            if consumed is None:
                await session.rollback()
                raise ServiceError(
                    "CONFIRMATION_INVALID", "Confirmation id could not be consumed", 400
                )

            level2_id = secrets.token_urlsafe(24)
            level2_expires = current + timedelta(seconds=get_settings().confirm_ttl_seconds)
            session.add(
                Confirmation(
                    id=level2_id,
                    user_id=user_id,
                    cart_version=view.version,
                    cart_hash=view.cart_hash,
                    total=view.total,
                    level=2,
                    parent_id=conf.id,
                    created_at=current,
                    expires_at=level2_expires,
                    used_at=None,
                )
            )
            await session.commit()
            return PlaceOrderResult(
                status="NEEDS_SECOND_CONFIRMATION",
                confirmation_id=level2_id,
                level=2,
                total=view.total,
                eta_minutes=view.eta_minutes or 0,
                expires_at=level2_expires,
                message=(
                    f"Order total Rs {view.total} exceeds Rs {LARGE_ORDER_THRESHOLD}. "
                    "Please confirm again with the new confirmation_id."
                ),
            )

        # Level-2 must trace back to a consumed level-1 confirmation for the exact same cart.
        if conf.level != 2 or conf.parent_id is None:
            raise ServiceError(
                "CONFIRMATION_INVALID", "Invalid second-level confirmation id", 400
            )
        parent = await session.scalar(
            select(Confirmation).where(
                Confirmation.id == conf.parent_id,
                Confirmation.user_id == user_id,
                Confirmation.level == 1,
                Confirmation.used_at.is_not(None),
                Confirmation.cart_version == view.version,
                Confirmation.cart_hash == view.cart_hash,
            )
        )
        if parent is None:
            raise ServiceError(
                "CONFIRMATION_INVALID", "Missing verified level-1 parent confirmation", 400
            )

    # WHY: Single atomic conditional UPDATE guarantees single-use even under concurrent requests.
    consumed = (
        await session.execute(
            update(Confirmation)
            .where(
                Confirmation.id == conf.id,
                Confirmation.user_id == user_id,
                Confirmation.used_at.is_(None),
                Confirmation.expires_at > current,
            )
            .values(used_at=current)
            .returning(Confirmation.id)
        )
    ).first()
    if consumed is None:
        await session.rollback()
        raise ServiceError("CONFIRMATION_INVALID", "Confirmation id already used or expired", 400)

    order_id = uuid4()
    eta = view.eta_minutes or 1
    session.add(
        Order(
            id=order_id,
            user_id=user_id,
            restaurant_id=view.restaurant_id,
            confirmation_id=conf.id,
            total=view.total,
            eta_minutes=eta,
            placed_at=current,
            cancelled_at=None,
        )
    )
    # Flush parent order row before dependent order_items (no ORM relationship declared).
    await session.flush()

    for item in view.items:
        session.add(
            OrderItem(
                order_id=order_id,
                dish_id=item.dish_id,
                name=item.name,
                unit_price=item.unit_price,
                quantity=item.quantity,
            )
        )

    await session.execute(delete(CartItem).where(CartItem.user_id == user_id))
    cart.restaurant_id = None
    cart.max_total = None
    cart.exclude_allergens = []
    cart.version = int(cart.version) + 1
    cart.updated_at = current

    await session.commit()
    return PlaceOrderResult(
        status="PLACED",
        order_id=order_id,
        level=conf.level,
        total=view.total,
        eta_minutes=eta,
        placed_at=current,
        message="Order placed successfully.",
    )


async def _build_order_view(
    session: AsyncSession, order: Order, *, now: datetime | None = None
) -> OrderView:
    rest_name = (
        await session.scalar(select(Restaurant.name).where(Restaurant.id == order.restaurant_id))
        or order.restaurant_id
    )
    rows = (
        await session.execute(
            select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.dish_id)
        )
    ).scalars().all()
    items = [
        OrderItemView(
            dish_id=r.dish_id,
            name=r.name,
            unit_price=int(r.unit_price),
            quantity=int(r.quantity),
            line_total=int(r.unit_price) * int(r.quantity),
        )
        for r in rows
    ]
    return OrderView(
        id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=rest_name,
        status=derive_status(order.placed_at, order.cancelled_at, now=now),
        total=int(order.total),
        eta_minutes=int(order.eta_minutes),
        placed_at=order.placed_at,
        cancelled_at=order.cancelled_at,
        items=items,
    )


async def list_orders(
    session: AsyncSession, user_id: UUID, *, now: datetime | None = None
) -> list[OrderView]:
    orders = (
        await session.execute(
            select(Order).where(Order.user_id == user_id).order_by(Order.placed_at.desc())
        )
    ).scalars().all()
    return [await _build_order_view(session, order, now=now) for order in orders]


async def track_order(
    session: AsyncSession,
    user_id: UUID,
    order_id: UUID | None = None,
    *,
    now: datetime | None = None,
) -> OrderView:
    if order_id is None:
        order = await session.scalar(
            select(Order).where(Order.user_id == user_id).order_by(Order.placed_at.desc()).limit(1)
        )
    else:
        # WHY: Cross-user and missing order ids both return NOT_FOUND.
        order = await session.scalar(
            select(Order).where(Order.id == order_id, Order.user_id == user_id)
        )
    if order is None:
        raise ServiceError("NOT_FOUND", "Order not found", 404)
    return await _build_order_view(session, order, now=now)


async def cancel_order(
    session: AsyncSession,
    user_id: UUID,
    order_id: UUID,
    *,
    now: datetime | None = None,
) -> OrderView:
    current = _utc_now(now)
    order = await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.user_id == user_id)
        .with_for_update()
    )
    if order is None:
        raise ServiceError("NOT_FOUND", "Order not found", 404)

    status = derive_status(order.placed_at, order.cancelled_at, now=current)
    if status not in CANCELLABLE_STATUSES:
        raise ServiceError(
            "CANCEL_NOT_ALLOWED",
            f"Cannot cancel order in status {status}",
            409,
        )

    order.cancelled_at = current
    await session.commit()
    return await _build_order_view(session, order, now=current)
