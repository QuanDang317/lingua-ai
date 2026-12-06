from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME, get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    enforce_rate_limit,
    login_rate_limiter,
)
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserMeResponse
from app.services.auth_service import (
    authenticate_user,
    refresh_access_token,
    register_user,
    revoke_refresh_token,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(response: Response, tokens: TokenResponse) -> None:
    is_secure = settings.APP_ENV.strip().lower() != "development"
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=tokens.access_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=tokens.refresh_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=f"{settings.API_V1_STR}/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path=f"{settings.API_V1_STR}/auth")


@router.post("/register", response_model=dict[str, Any], status_code=201)
async def register_endpoint(
    request: Request,
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    await enforce_rate_limit(
        key=f"register:{client_ip}",
        max_requests=30,
        window_seconds=60,
        detail="Quá nhiều yêu cầu đăng ký từ IP này. Vui lòng thử lại sau.",
    )
    user, tokens = await register_user(db, payload)
    _set_auth_cookies(response, tokens)
    return {
        "user": UserMeResponse.model_validate(user).model_dump(mode="json"),
        "tokens": tokens.model_dump(mode="json"),
    }


@router.post("/login", response_model=dict[str, Any])
async def login_endpoint(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    retry_after = login_rate_limiter.check(client_ip, str(payload.email))
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Quá nhiều lần đăng nhập thất bại/liên tiếp. Vui lòng thử lại sau.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        user, tokens = await authenticate_user(db, payload)
    except HTTPException:
        login_rate_limiter.record_attempt(client_ip, str(payload.email), success=False)
        raise

    login_rate_limiter.record_attempt(client_ip, str(payload.email), success=True)
    _set_auth_cookies(response, tokens)
    return {
        "user": UserMeResponse.model_validate(user).model_dump(mode="json"),
        "tokens": tokens.model_dump(mode="json"),
    }


@router.post("/demo-login", response_model=dict[str, Any])
async def demo_login_endpoint(
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Instant login into the seeded student account (learner@lingua.ai) in development mode only."""
    if settings.APP_ENV.strip().lower() != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo login is disabled outside development environment.",
        )

    user = (
        await db.execute(
            select(User)
            .options(selectinload(User.profile))
            .where(User.email == "learner@lingua.ai")
        )
    ).scalar_one()
    tokens = TokenResponse(
        access_token=create_access_token(user.id, {"email": user.email}),
        refresh_token=create_refresh_token(user.id),
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )
    _set_auth_cookies(response, tokens)
    return {
        "user": UserMeResponse.model_validate(user).model_dump(mode="json"),
        "tokens": tokens.model_dump(mode="json"),
    }


@router.post("/refresh", response_model=TokenResponse)
async def refresh_endpoint(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    await enforce_rate_limit(
        key=f"refresh:{client_ip}",
        max_requests=30,
        window_seconds=60,
        detail="Quá nhiều yêu cầu làm mới phiên đăng nhập. Vui lòng thử lại sau.",
    )
    refresh_tok = (
        payload.refresh_token
        if payload and payload.refresh_token
        else request.cookies.get(REFRESH_COOKIE_NAME)
    )
    if not refresh_tok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thiếu refresh token.",
        )
    tokens = await refresh_access_token(db, refresh_tok)
    _set_auth_cookies(response, tokens)
    return tokens


@router.post("/logout", response_model=dict[str, str])
async def logout_endpoint(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    refresh_tok = (
        payload.refresh_token
        if payload and payload.refresh_token
        else request.cookies.get(REFRESH_COOKIE_NAME)
    )
    if refresh_tok:
        await revoke_refresh_token(db, refresh_tok)
    _clear_auth_cookies(response)
    return {"status": "logged_out"}


@router.get("/me", response_model=UserMeResponse)
async def get_me_endpoint(
    current_user: User = Depends(get_current_user),
) -> UserMeResponse:
    return UserMeResponse.model_validate(current_user)
