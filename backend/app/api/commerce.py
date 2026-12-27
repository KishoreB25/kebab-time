from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_user
from app.db import get_session
from app.services.cart import CartView, get_cart
from app.services.errors import ServiceError
from app.services.orders import OrderView, list_orders, track_order
from app.services.search import MenuResult, SearchResult, get_menu, search_restaurants

router = APIRouter(prefix="/api", tags=["commerce"])


def _error_response(exc: ServiceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content={"ok": False, "error_code": exc.code, "message": exc.message},
    )


@router.get("/restaurants", response_model=SearchResult)
async def list_restaurants(
    query: str | None = None,
    cuisine: str | None = None,
    veg_only: bool | None = None,
    max_price: int | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_eta_minutes: int | None = Query(default=None, gt=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    exclude_allergens: list[str] | None = Query(default=None),
    limit: int = Query(default=8, ge=1, le=20),
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        return await search_restaurants(
            session,
            user_id,
            query=query,
            cuisine=cuisine,
            veg_only=veg_only,
            max_price=max_price,
            min_rating=min_rating,
            max_eta_minutes=max_eta_minutes,
            min_spice=min_spice,
            exclude_allergens=exclude_allergens,
            limit=limit,
        )
    except ServiceError as exc:
        return _error_response(exc)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuResult)
async def restaurant_menu(
    restaurant_id: str,
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        return await get_menu(session, user_id, restaurant_id)
    except ServiceError as exc:
        return _error_response(exc)


@router.get("/cart", response_model=CartView)
async def read_cart(
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        return await get_cart(session, user_id)
    except ServiceError as exc:
        return _error_response(exc)


@router.get("/orders", response_model=list[OrderView])
async def read_orders(
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    return await list_orders(session, user_id)


@router.get("/orders/{order_id}", response_model=OrderView)
async def read_order(
    order_id: UUID,
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        return await track_order(session, user_id, order_id)
    except ServiceError as exc:
        return _error_response(exc)
