from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    eval_rate_limiter,
    hash_password,
    issue_token,
    require_user,
    revoke_mcp_token,
    verify_password,
)
from app.config import get_settings
from app.db import get_session
from app.models import ApiToken, Profile, User
from app.schemas import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    GoogleAuthRequest,
    LoginRequest,
    McpTokenCreatedResponse,
    McpTokenSummary,
    ProfileResponse,
    ProfileUpdate,
    SignupRequest,
)
from app.services.eta import city_center
from app.services.google_auth import GoogleTokenError, verify_google_id_token

router = APIRouter(prefix="/api", tags=["auth"])


def _normalize_email(email: str) -> str:
    normalized = email.strip().lower()
    if "@" not in normalized or "." not in normalized.split("@")[-1]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid email format",
        )
    return normalized


def _dedupe_allergens(allergens: list) -> list[str]:
    return sorted({a.value if hasattr(a, "value") else str(a) for a in allergens})


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    body: SignupRequest,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    email = _normalize_email(body.email)
    existing = await session.scalar(select(User.id).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    lat, lng = await city_center(session, body.city.value)
    user_id = uuid4()
    user = User(
        id=user_id,
        email=email,
        password_hash=hash_password(body.password),
        is_eval=False,
    )
    profile = Profile(
        user_id=user_id,
        diet=body.diet.value,
        allergens=_dedupe_allergens(body.allergens),
        budget=body.budget,
        city=body.city.value,
        address=body.address,
        lat=lat,
        lng=lng,
    )
    session.add(user)
    # Flush parent user row before dependent profile (no ORM relationship declared).
    await session.flush()
    session.add(profile)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            ) from None
        raise

    raw_token, _, expires_at = await issue_token(session, user_id, "session")
    await session.commit()
    return AuthResponse(
        token=raw_token,
        expires_at=expires_at,
        profile=ProfileResponse.model_validate(profile),
    )


@router.post("/auth/login", response_model=AuthResponse)
async def login(
    body: LoginRequest,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    email = _normalize_email(body.email)
    user = await session.scalar(select(User).where(User.email == email))
    # WHY: Return identical 401 message for missing user and wrong password to prevent enumeration.
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    profile = await session.get(Profile, user.id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    raw_token, _, expires_at = await issue_token(session, user.id, "session")
    await session.commit()
    return AuthResponse(
        token=raw_token,
        expires_at=expires_at,
        profile=ProfileResponse.model_validate(profile),
    )


@router.post("/auth/google", response_model=AuthResponse)
async def google_login(
    body: GoogleAuthRequest,
    session: AsyncSession = Depends(get_session),
) -> AuthResponse:
    settings = get_settings()
    if not settings.google_auth_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is not configured",
        )

    try:
        claims = await verify_google_id_token(
            body.credential, settings.google_client_id.strip()
        )
    except GoogleTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from None

    email = _normalize_email(str(claims["email"]))
    user = await session.scalar(select(User).where(User.email == email))
    is_new_user = False

    if user is None:
        lat, lng = await city_center(session, body.city.value)
        user_id = uuid4()
        user = User(
            id=user_id,
            email=email,
            # WHY: Google-authenticated accounts have no local password; password_hash stays NULL.
            password_hash=None,
            is_eval=False,
        )
        profile = Profile(
            user_id=user_id,
            diet=body.diet.value,
            allergens=[],
            budget=500,
            city=body.city.value,
            address=None,
            lat=lat,
            lng=lng,
        )
        session.add(user)
        try:
            await session.flush()
            session.add(profile)
            await session.flush()
            is_new_user = True
        except IntegrityError as exc:
            await session.rollback()
            if getattr(exc.orig, "sqlstate", None) != "23505":
                raise
            user = await session.scalar(select(User).where(User.email == email))
            if user is None:
                raise
            profile = await session.get(Profile, user.id)
    else:
        profile = await session.get(Profile, user.id)

    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    raw_token, _, expires_at = await issue_token(session, user.id, "session")
    await session.commit()
    return AuthResponse(
        token=raw_token,
        expires_at=expires_at,
        profile=ProfileResponse.model_validate(profile),
        is_new_user=is_new_user,
    )


@router.get("/me/profile", response_model=ProfileResponse)
async def get_my_profile(
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ProfileResponse:
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    return ProfileResponse.model_validate(profile)


@router.put("/me/profile", response_model=ProfileResponse)
async def update_my_profile(
    body: ProfileUpdate,
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> ProfileResponse:
    if (body.lat is None) != (body.lng is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide both lat and lng together",
        )

    profile = await session.get(Profile, user_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    if body.diet is not None:
        profile.diet = body.diet.value
    if body.allergens is not None:
        profile.allergens = _dedupe_allergens(body.allergens)
    if body.budget is not None:
        profile.budget = body.budget
    if body.address is not None:
        profile.address = body.address

    city_changed = body.city is not None and body.city.value != profile.city
    if body.city is not None:
        profile.city = body.city.value

    if body.lat is not None and body.lng is not None:
        profile.lat = body.lat
        profile.lng = body.lng
    elif city_changed:
        profile.lat, profile.lng = await city_center(session, profile.city)

    profile.updated_at = datetime.now(UTC)
    await session.commit()
    return ProfileResponse.model_validate(profile)


@router.post(
    "/me/mcp-token",
    response_model=McpTokenCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_mcp_token(
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> McpTokenCreatedResponse:
    raw_token, prefix, expires_at = await issue_token(session, user_id, "mcp")
    await session.commit()
    return McpTokenCreatedResponse(token=raw_token, prefix=prefix, expires_at=expires_at)


@router.get("/me/mcp-tokens", response_model=list[McpTokenSummary])
async def list_mcp_tokens(
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> list[McpTokenSummary]:
    stmt = (
        select(
            ApiToken.token_prefix,
            ApiToken.created_at,
            ApiToken.expires_at,
            ApiToken.revoked_at,
        )
        .where(ApiToken.user_id == user_id, ApiToken.kind == "mcp")
        .order_by(ApiToken.created_at.desc())
    )
    rows = (await session.execute(stmt)).all()
    return [
        McpTokenSummary(
            prefix=row.token_prefix,
            created_at=row.created_at,
            expires_at=row.expires_at,
            revoked_at=row.revoked_at,
        )
        for row in rows
    ]


@router.delete("/me/mcp-token/{prefix}")
async def delete_mcp_token(
    prefix: str,
    user_id: UUID = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    revoked = await revoke_mcp_token(session, user_id, prefix)
    if not revoked:
        # WHY: Same 404 whether token doesn't exist or belongs to another user.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")
    await session.commit()
    return {"ok": True}


@router.post("/eval/token", response_model=EvalTokenResponse)
async def create_eval_token(
    body: EvalTokenRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> EvalTokenResponse:
    settings = get_settings()
    ip = _client_ip(request)
    if not eval_rate_limiter.check(ip, settings.eval_token_rate_limit_per_min):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded for eval tokens",
            headers={"Retry-After": "60"},
        )

    lat, lng = await city_center(session, body.city.value)
    user_id = uuid4()
    session.add(User(id=user_id, email=None, password_hash=None, is_eval=True))
    # Flush parent user row before dependent profile (no ORM relationship declared).
    await session.flush()
    session.add(
        Profile(
            user_id=user_id,
            diet=body.diet.value,
            allergens=_dedupe_allergens(body.allergens),
            budget=body.budget,
            city=body.city.value,
            address=f"{body.city.value} Center",
            lat=lat,
            lng=lng,
        )
    )
    await session.flush()
    raw_token, _, _ = await issue_token(session, user_id, "eval")
    await session.commit()
    return EvalTokenResponse(token=raw_token)
