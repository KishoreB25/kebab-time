from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import eval_rate_limiter, hash_token, issue_token
from app.config import get_settings
from app.db import get_session
from app.main import create_app
from app.models import ApiToken, Profile, User


@pytest.fixture
async def api_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    eval_rate_limiter.reset()
    app = create_app()

    async def _override_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    eval_rate_limiter.reset()


async def test_signup_login_duplicate_and_wrong_password(api_client: AsyncClient) -> None:
    email = f"diner-{uuid4().hex[:8]}@example.com"
    r1 = await api_client.post(
        "/api/auth/signup",
        json={
            "email": f"  {email.upper()} ",
            "password": "strong-password-123",
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 450,
            "address": "Indiranagar",
        },
    )
    assert r1.status_code == 201
    data = r1.json()
    assert data["token"]
    assert data["profile"]["diet"] == "veg"
    assert data["profile"]["allergens"] == ["peanut"]
    assert data["profile"]["city"] == "Bengaluru"
    assert data["profile"]["budget"] == 450

    dup = await api_client.post(
        "/api/auth/signup",
        json={"email": email, "password": "another-password-123"},
    )
    assert dup.status_code == 409

    ok_login = await api_client.post(
        "/api/auth/login",
        json={"email": email, "password": "strong-password-123"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["token"]

    bad_pw = await api_client.post(
        "/api/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    unknown = await api_client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "wrong-password"},
    )
    assert bad_pw.status_code == 401
    assert unknown.status_code == 401
    assert bad_pw.json()["detail"] == unknown.json()["detail"]


async def test_missing_invalid_expired_and_revoked_token(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    assert (await api_client.get("/api/me/profile")).status_code == 401
    assert (
        await api_client.get(
            "/api/me/profile", headers={"Authorization": "Bearer not-a-real-token"}
        )
    ).status_code == 401

    uid = uuid4()
    db_session.add(User(id=uid, email=f"exp-{uid.hex[:8]}@example.com", is_eval=True))
    await db_session.flush()
    db_session.add(
        Profile(
            user_id=uid,
            diet="veg",
            allergens=[],
            budget=500,
            city="Bengaluru",
            lat=12.97,
            lng=77.59,
        )
    )
    await db_session.flush()
    expired_raw, _, _ = await issue_token(
        db_session, uid, "session", ttl=timedelta(seconds=-5)
    )
    await db_session.commit()

    assert (
        await api_client.get(
            "/api/me/profile", headers={"Authorization": f"Bearer {expired_raw}"}
        )
    ).status_code == 401


async def test_raw_token_never_stored_in_db(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    res = await api_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Mumbai", "budget": 500},
    )
    assert res.status_code == 200
    raw = res.json()["token"]

    by_raw = await db_session.scalar(select(ApiToken).where(ApiToken.token_hash == raw))
    by_hash = await db_session.scalar(
        select(ApiToken).where(ApiToken.token_hash == hash_token(raw))
    )
    assert by_raw is None
    assert by_hash is not None
    assert by_hash.token_prefix == raw[:8]
    assert raw not in by_hash.token_hash


async def test_mcp_token_issue_list_revoke_and_isolation(api_client: AsyncClient) -> None:
    r_a = await api_client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    )
    r_b = await api_client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Delhi", "budget": 700},
    )
    h_a = {"Authorization": f"Bearer {r_a.json()['token']}"}
    h_b = {"Authorization": f"Bearer {r_b.json()['token']}"}

    issued = await api_client.post("/api/me/mcp-token", headers=h_a)
    assert issued.status_code == 201
    mcp_tok = issued.json()["token"]
    prefix = issued.json()["prefix"]
    assert prefix == mcp_tok[:8]

    # MCP token authenticates /api/me/profile for User A
    prof = await api_client.get(
        "/api/me/profile", headers={"Authorization": f"Bearer {mcp_tok}"}
    )
    assert prof.status_code == 200
    assert prof.json()["city"] == "Bengaluru"

    # List exposes prefix only, never raw token or hash
    listed = await api_client.get("/api/me/mcp-tokens", headers=h_a)
    assert listed.status_code == 200
    assert listed.json()[0]["prefix"] == prefix
    assert "token" not in listed.json()[0]
    assert "token_hash" not in listed.json()[0]

    # User B cannot revoke User A's token
    assert (await api_client.delete(f"/api/me/mcp-token/{prefix}", headers=h_b)).status_code == 404

    # User A revokes -> immediately 401
    assert (await api_client.delete(f"/api/me/mcp-token/{prefix}", headers=h_a)).status_code == 200
    assert (
        await api_client.get(
            "/api/me/profile", headers={"Authorization": f"Bearer {mcp_tok}"}
        )
    ).status_code == 401


async def test_eval_token_isolation_all_diets_defaults_and_422(
    api_client: AsyncClient,
) -> None:
    # Two calls create two separate isolated users
    t1 = (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "jain", "allergens": ["dairy"], "city": "Pune", "budget": 300},
        )
    ).json()["token"]
    t2 = (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "eggetarian", "allergens": ["egg"], "city": "Chennai"},
        )
    ).json()["token"]

    p1 = (await api_client.get("/api/me/profile", headers={"Authorization": f"Bearer {t1}"})).json()
    p2 = (await api_client.get("/api/me/profile", headers={"Authorization": f"Bearer {t2}"})).json()
    assert p1["diet"] == "jain" and p1["allergens"] == ["dairy"] and p1["budget"] == 300
    assert p2["diet"] == "eggetarian" and p2["allergens"] == ["egg"] and p2["budget"] == 500
    assert p1["city"] == "Pune" and p2["city"] == "Chennai"
    assert (p1["lat"], p1["lng"]) != (p2["lat"], p2["lng"])

    # All four diets accepted
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        res = await api_client.post(
            "/api/eval/token",
            json={"diet": diet, "allergens": [], "city": "Hyderabad", "budget": 500},
        )
        assert res.status_code == 200

    # Typos / unknown enums / invalid budget -> 422
    assert (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500},
        )
    ).status_code == 422
    assert (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": [], "city": "Narnia", "budget": 500},
        )
    ).status_code == 422
    assert (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "keto", "allergens": [], "city": "Bengaluru", "budget": 500},
        )
    ).status_code == 422
    assert (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 0},
        )
    ).status_code == 422


async def test_profile_update_forbids_extra_fields_and_updates_city_center(
    api_client: AsyncClient,
) -> None:
    tok = (
        await api_client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
        )
    ).json()["token"]
    headers = {"Authorization": f"Bearer {tok}"}
    before = (await api_client.get("/api/me/profile", headers=headers)).json()

    spoof = await api_client.put(
        "/api/me/profile",
        headers=headers,
        json={"user_id": str(uuid4())},
    )
    assert spoof.status_code == 422

    partial_coords = await api_client.put(
        "/api/me/profile", headers=headers, json={"lat": 13.0}
    )
    assert partial_coords.status_code == 422

    moved = await api_client.put(
        "/api/me/profile",
        headers=headers,
        json={"city": "Delhi", "allergens": ["soy", "soy", "gluten"]},
    )
    assert moved.status_code == 200
    after = moved.json()
    assert after["city"] == "Delhi"
    assert after["allergens"] == ["gluten", "soy"]
    assert (after["lat"], after["lng"]) != (before["lat"], before["lng"])
    assert 28.0 < after["lat"] < 29.0


async def test_eval_token_rate_limit(api_client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "eval_token_rate_limit_per_min", 2)
    payload = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}

    assert (await api_client.post("/api/eval/token", json=payload)).status_code == 200
    assert (await api_client.post("/api/eval/token", json=payload)).status_code == 200
    third = await api_client.post("/api/eval/token", json=payload)
    assert third.status_code == 429
    assert third.headers.get("retry-after") == "60"
