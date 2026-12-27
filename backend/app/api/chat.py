"""SSE chat and human confirmation endpoints."""

import json
import os
from collections.abc import AsyncIterator
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.loop import open_mcp_executor, run_agent_turn
from app.auth import require_user
from app.db import get_session, get_session_factory
from app.models import ChatMessage
from app.schemas import StrictModel

router = APIRouter(prefix="/api/chat", tags=["chat"])
_bearer = HTTPBearer(auto_error=False)


class ChatRequest(StrictModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: UUID | None = None


class ConfirmRequest(StrictModel):
    confirmation_id: str = Field(min_length=1, max_length=200)
    session_id: UUID | None = None


def _format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _local_mcp_url(request: Request) -> str:
    """Target our own /mcp endpoint over local loopback to avoid unnecessary external hops."""
    port = request.url.port
    if port is None:
        port = int(os.environ.get("PORT", "8000"))
    return f"http://127.0.0.1:{port}/mcp"


@router.post("")
async def chat(
    body: ChatRequest,
    request: Request,
    user_id: UUID = Depends(require_user),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> StreamingResponse:
    assert credentials is not None
    raw_token = credentials.credentials
    mcp_url = _local_mcp_url(request)
    sid = body.session_id or uuid4()

    async def _stream() -> AsyncIterator[str]:
        try:
            async with open_mcp_executor(mcp_url, raw_token) as executor:
                async with get_session_factory()() as session:
                    async for evt in run_agent_turn(
                        session,
                        user_id=user_id,
                        session_id=sid,
                        user_message=body.message,
                        executor=executor,
                    ):
                        yield _format_sse(evt["event"], evt["data"])
        except Exception as exc:
            yield _format_sse(
                "error",
                {"error_code": "CHAT_ERROR", "message": f"Stream error: {type(exc).__name__}"},
            )

    return StreamingResponse(
        _stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/confirm")
async def confirm_order(
    body: ConfirmRequest,
    request: Request,
    user_id: UUID = Depends(require_user),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> JSONResponse:
    """Explicit human confirmation button handler calling place_order through /mcp."""
    assert credentials is not None
    raw_token = credentials.credentials
    mcp_url = _local_mcp_url(request)

    async with open_mcp_executor(mcp_url, raw_token) as executor:
        result = await executor.call_tool(
            "place_order", {"confirmation_id": body.confirmation_id}
        )
        cart_payload = await executor.call_tool("view_cart", {})

    if body.session_id is not None:
        session.add(
            ChatMessage(
                user_id=user_id,
                session_id=body.session_id,
                role="system_event",
                content={"type": "confirm_click", "result": result},
            )
        )
        await session.commit()

    status_code = 200 if result.get("ok") else 400
    return JSONResponse(
        status_code=status_code,
        content={**result, "cart": cart_payload.get("cart")},
    )


@router.get("/sessions/{session_id}")
async def get_chat_session(
    session_id: UUID,
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    """Return chat history strictly scoped to the authenticated user and session."""
    rows = (
        await session.execute(
            select(ChatMessage)
            .where(ChatMessage.user_id == user_id, ChatMessage.session_id == session_id)
            .order_by(ChatMessage.id.asc())
        )
    ).scalars().all()
    return [
        {
            "id": row.id,
            "role": row.role,
            "content": row.content,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]
