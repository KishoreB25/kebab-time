"""Cryptographic verification for Google Identity Services (GIS) ID tokens.

Uses PyJWT + cryptography (already installed via mcp==2.4.1) and httpx to fetch
and cache Google's public JWKS keys. Never decodes tokens without RS256 verification.
"""

import time
from typing import Any

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]
JWKS_CACHE_TTL_S = 3600.0

_jwks_cache: tuple[float, dict[str, dict[str, Any]]] | None = None


class GoogleTokenError(Exception):
    """Raised when a Google ID token is malformed, expired, unverified, or invalid."""


def clear_jwks_cache() -> None:
    global _jwks_cache
    _jwks_cache = None


async def _fetch_jwks(
    *, force_refresh: bool = False, http_client: httpx.AsyncClient | None = None
) -> dict[str, dict[str, Any]]:
    global _jwks_cache
    now = time.monotonic()
    if not force_refresh and _jwks_cache is not None and _jwks_cache[0] > now:
        return _jwks_cache[1]

    try:
        if http_client is not None:
            resp = await http_client.get(GOOGLE_JWKS_URL, timeout=5.0)
        else:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(GOOGLE_JWKS_URL)
        resp.raise_for_status()
        raw_keys = resp.json().get("keys") or []
    except Exception as exc:
        raise GoogleTokenError("Could not fetch Google signing keys") from exc

    keys_by_kid: dict[str, dict[str, Any]] = {}
    for jwk in raw_keys:
        kid = jwk.get("kid")
        if kid and jwk.get("kty") == "RSA":
            keys_by_kid[kid] = jwk

    if not keys_by_kid:
        raise GoogleTokenError("Google signing key set is empty")

    _jwks_cache = (now + JWKS_CACHE_TTL_S, keys_by_kid)
    return keys_by_kid


async def verify_google_id_token(
    credential: str,
    client_id: str,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Verify RS256 signature, issuer, audience, expiry, and email_verified."""
    try:
        header = jwt.get_unverified_header(credential)
    except jwt.PyJWTError as exc:
        raise GoogleTokenError("Invalid Google token header") from exc

    kid = header.get("kid")
    alg = header.get("alg")
    # WHY: Pin RS256 explicitly to block 'none' or HS256 key-confusion attacks.
    if alg != "RS256" or not kid:
        raise GoogleTokenError("Unsupported Google token algorithm or missing kid")

    keys = await _fetch_jwks(http_client=http_client)
    jwk = keys.get(kid)
    if jwk is None:
        # Handle key rotation cleanly with a single forced refresh.
        keys = await _fetch_jwks(force_refresh=True, http_client=http_client)
        jwk = keys.get(kid)
    if jwk is None:
        raise GoogleTokenError("Unknown Google signing key")

    try:
        public_key = RSAAlgorithm.from_jwk(jwk)
        claims = jwt.decode(
            credential,
            public_key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=GOOGLE_ISSUERS,
            options={"require": ["exp", "iat", "aud", "iss", "sub", "email"]},
        )
    except jwt.PyJWTError as exc:
        raise GoogleTokenError("Invalid or expired Google ID token") from exc

    # WHY: Require explicit boolean True so unverified Google accounts cannot take over existing emails.
    if claims.get("email_verified") is not True:
        raise GoogleTokenError("Google account email is not verified")

    return claims
