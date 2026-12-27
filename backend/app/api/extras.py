"""Bonus endpoints (11B IST/weather suggestions) sharing auth and service guardrails."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_user
from app.db import get_session
from app.services.suggestions import SuggestionResponse, get_suggestions

router = APIRouter(prefix="/api", tags=["extras"])


@router.get("/suggestions", response_model=SuggestionResponse)
async def suggestions(
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> SuggestionResponse:
    return await get_suggestions(session, user_id)
