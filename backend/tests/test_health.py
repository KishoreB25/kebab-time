from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app


async def test_health_ok() -> None:
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


async def test_no_wildcard_cors_with_credentials() -> None:
    cfg = Settings(web_origin="*, https://genie.example.com/,  http://localhost:3000 ")
    assert cfg.allowed_origins == ["https://genie.example.com", "http://localhost:3000"]
    assert "*" not in cfg.allowed_origins

    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        blocked = await client.options(
            "/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        allowed = await client.options(
            "/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert blocked.headers.get("access-control-allow-origin") is None
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
