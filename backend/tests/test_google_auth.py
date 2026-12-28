"""Tests for Google Identity Services ID token verification and /api/auth/google."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
import json
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.main import create_app
from app.models import User
from app.services import google_auth

TEST_CLIENT_ID = "123456789-test.apps.googleusercontent.com"
TEST_KID = "test-kid-1"


def _make_rsa_pair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk["kid"] = TEST_KID
    jwk["alg"] = "RS256"
    jwk["use"] = "sig"
    return private_key, jwk


def _sign_token(private_key, *, email: str, aud: str = TEST_CLIENT_ID, iss: str = "https://accounts.google.com", email_verified=True, exp_delta_s: int = 300, alg: str = "RS256", kid: str = TEST_KID) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": f"google-sub-{uuid4().hex[:8]}",
        "email": email,
        "email_verified": email_verified,
        "aud": aud,
        "iss": iss,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_delta_s)).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm=alg, headers={"kid": kid})


@pytest.fixture
async def api_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    google_auth.clear_jwks_cache()
    get_settings.cache_clear()
    app = create_app()

    async def _override_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    google_auth.clear_jwks_cache()
    get_settings.cache_clear()


async def test_verify_google_token_checks_signature_aud_iss_exp_verified() -> None:
    priv, jwk = _make_rsa_pair()
    other_priv, _ = _make_rsa_pair()

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"keys": [jwk]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_http:
        valid = _sign_token(priv, email="alice@example.com")
        claims = await google_auth.verify_google_id_token(
            valid, TEST_CLIENT_ID, http_client=mock_http
        )
        assert claims["email"] == "alice@example.com"

        # Wrong audience rejected
        with pytest.raises(google_auth.GoogleTokenError):
            await google_auth.verify_google_id_token(
                _sign_token(priv, email="alice@example.com", aud="other-client"),
                TEST_CLIENT_ID,
                http_client=mock_http,
            )

        # Wrong issuer rejected
        with pytest.raises(google_auth.GoogleTokenError):
            await google_auth.verify_google_id_token(
                _sign_token(priv, email="alice@example.com", iss="https://evil.example"),
                TEST_CLIENT_ID,
                http_client=mock_http,
            )

        # Expired token rejected
        with pytest.raises(google_auth.GoogleTokenError):
            await google_auth.verify_google_id_token(
                _sign_token(priv, email="alice@example.com", exp_delta_s=-10),
                TEST_CLIENT_ID,
                http_client=mock_http,
            )

        # Unverified email rejected
        with pytest.raises(google_auth.GoogleTokenError):
            await google_auth.verify_google_id_token(
                _sign_token(priv, email="alice@example.com", email_verified=False),
                TEST_CLIENT_ID,
                http_client=mock_http,
            )

        # Forged signature rejected
        with pytest.raises(google_auth.GoogleTokenError):
            await google_auth.verify_google_id_token(
                _sign_token(other_priv, email="alice@example.com"),
                TEST_CLIENT_ID,
                http_client=mock_http,
            )


async def test_google_endpoint_503_when_unconfigured(
    api_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    get_settings.cache_clear()
    res = await api_client.post(
        "/api/auth/google",
        json={"credential": "x" * 40},
    )
    assert res.status_code == 503


async def test_google_endpoint_creates_then_reuses_user_and_rejects_extra_fields(
    api_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    priv, jwk = _make_rsa_pair()
    email = f"guser-{uuid4().hex[:8]}@example.com"
    monkeypatch.setenv("GOOGLE_CLIENT_ID", TEST_CLIENT_ID)
    get_settings.cache_clear()

    async def fake_fetch_jwks(*, force_refresh: bool = False, http_client=None):
        _ = (force_refresh, http_client)
        return {TEST_KID: jwk}

    monkeypatch.setattr(google_auth, "_fetch_jwks", fake_fetch_jwks)

    # Extra fields like email / user_id must be rejected by StrictModel.
    bad = await api_client.post(
        "/api/auth/google",
        json={"credential": _sign_token(priv, email=email), "email": "spoof@example.com"},
    )
    assert bad.status_code == 422

    # First sign-in creates a passwordless user + profile and sets is_new_user=True.
    r1 = await api_client.post(
        "/api/auth/google",
        json={"credential": _sign_token(priv, email=email), "city": "Mumbai", "diet": "jain"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["is_new_user"] is True
    assert d1["token"]
    assert d1["profile"]["city"] == "Mumbai"
    assert d1["profile"]["diet"] == "jain"

    user = await db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    assert user.password_hash is None

    # Second sign-in reuses existing account with is_new_user=False.
    r2 = await api_client.post(
        "/api/auth/google",
        json={"credential": _sign_token(priv, email=email), "city": "Delhi", "diet": "nonveg"},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["is_new_user"] is False
    assert d2["profile"]["city"] == "Mumbai"
    assert d2["profile"]["diet"] == "jain"

    # Password login on a Google-only account fails cleanly with 401.
    pw = await api_client.post(
        "/api/auth/login",
        json={"email": email, "password": "anything-at-all"},
    )
    assert pw.status_code == 401
