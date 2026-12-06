from contextlib import asynccontextmanager
from typing import AsyncGenerator
import logging
import time
from urllib.parse import urlparse

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME
from app.api.v1.router import api_router
from app.core.config import get_allowed_origins, settings
from app.core.redis import cache_store
from app.seeds.run_seed import ensure_database_seeded

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting %s Backend API...", settings.APP_NAME)
    await cache_store.initialize()
    await ensure_database_seeded()
    yield
    logger.info("Shutting down %s Backend API...", settings.APP_NAME)


app = FastAPI(
    title="LinguaAI – Adaptive Language Learning & Real-Time Voice Tutor API",
    version="1.0.0",
    description=(
        "Production-grade Backend API for LinguaAI supporting English (CEFR A1-C2, TOEIC, IELTS) "
        "and Chinese Mandarin (Pinyin & Tone Sandhi, HSK 3.0 9-Band vs HSK 2.0 6-Level, HSKK)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_CSRF_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_CSRF_COOKIE_NAMES = (
    ACCESS_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    "lingua_access_token",
    "lingua_refresh_token",
)
_CSRF_EXEMPT_PATHS = {
    f"{settings.API_V1_STR}/auth/login",
    f"{settings.API_V1_STR}/auth/register",
    f"{settings.API_V1_STR}/auth/demo-login",
}
_CSRF_COOKIE_AUTH_PATHS = {
    f"{settings.API_V1_STR}/auth/refresh",
    f"{settings.API_V1_STR}/auth/logout",
}


def _apply_security_headers(response: Response, elapsed_ms: float) -> None:
    response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.APP_ENV.strip().lower() != "development":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


def _is_csrf_valid(request: Request) -> bool:
    if request.method.upper() not in _CSRF_METHODS:
        return True
    if request.url.path in _CSRF_EXEMPT_PATHS:
        return True

    has_auth_cookie = any(bool(request.cookies.get(name)) for name in _CSRF_COOKIE_NAMES)
    if not has_auth_cookie:
        return True

    auth_header = request.headers.get("authorization", "")
    if (
        request.url.path not in _CSRF_COOKIE_AUTH_PATHS
        and auth_header.lower().startswith("bearer ")
        and auth_header[7:].strip()
    ):
        return True

    allowed_origins = set(get_allowed_origins())
    origin = request.headers.get("origin")
    if origin is not None:
        return origin.strip().rstrip("/") in allowed_origins

    referer = request.headers.get("referer")
    if referer is not None:
        parsed = urlparse(referer.strip())
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}".rstrip("/") in allowed_origins

    return False


@app.middleware("http")
async def security_and_timing_middleware(
    request: Request, call_next
) -> Response:
    start_ns = time.perf_counter_ns()
    client_ip = request.client.host if request.client else "unknown"

    if not _is_csrf_valid(request):
        elapsed_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000, 2)
        logger.warning(
            "csrf_blocked method=%s path=%s client=%s origin=%s referer=%s",
            request.method,
            request.url.path,
            client_ip,
            request.headers.get("origin"),
            request.headers.get("referer"),
        )
        csrf_response = JSONResponse(
            status_code=403,
            content={"detail": "CSRF origin validation failed"},
        )
        _apply_security_headers(csrf_response, elapsed_ms)
        return csrf_response

    try:
        response: Response = await call_next(request)
    except Exception as exc:
        elapsed_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000, 2)
        logger.exception(
            "request_exception method=%s path=%s client=%s duration_ms=%s error=%s",
            request.method,
            request.url.path,
            client_ip,
            elapsed_ms,
            type(exc).__name__,
        )
        raise

    elapsed_ms = round((time.perf_counter_ns() - start_ns) / 1_000_000, 2)
    if response.status_code >= 500:
        logger.error(
            "request_error method=%s path=%s status=%s client=%s duration_ms=%s",
            request.method,
            request.url.path,
            response.status_code,
            client_ip,
            elapsed_ms,
        )
    elif response.status_code >= 400:
        logger.warning(
            "request_client_error method=%s path=%s status=%s client=%s duration_ms=%s",
            request.method,
            request.url.path,
            response.status_code,
            client_ip,
            elapsed_ms,
        )

    _apply_security_headers(response, elapsed_ms)
    return response


app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    return {
        "service": "LinguaAI Backend API",
        "version": "1.0.0",
        "docs_url": "/docs",
        "health_url": f"{settings.API_V1_STR}/health",
    }
