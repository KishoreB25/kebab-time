import contextlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.commerce import router as commerce_router
from app.api.extras import router as extras_router
from app.config import get_settings
from app.mcp.server import build_transport_security, create_mcp_server


def create_app() -> FastAPI:
    settings = get_settings()
    mcp = create_mcp_server()
    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=build_transport_security(),
    )

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp.session_manager.run():
            yield

    app = FastAPI(
        title="Twiggy Genie API",
        version="0.1.0",
        description="Commerce API, remote MCP server, and Genie ordering agent.",
        lifespan=lifespan,
    )

    # WHY: Never allow wildcard '*' together with credentialed requests; bind strictly to WEB_ORIGIN.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, bool]:
        return {"ok": True}

    # Register ALL /api and /health routes BEFORE mounting the MCP app at '/'.
    app.include_router(auth_router)
    app.include_router(commerce_router)
    app.include_router(chat_router)
    app.include_router(extras_router)

    app.state.mcp = mcp
    app.mount("/", mcp_app)

    return app


app = create_app()
