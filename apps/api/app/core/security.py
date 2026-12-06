from collections import OrderedDict, deque
from datetime import datetime, timedelta, timezone
import time
from typing import Any
import uuid

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str | uuid.UUID, extra_claims: dict[str, Any] | None = None) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str | uuid.UUID) -> str:
    """Create a signed JWT refresh token."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    """Decode and validate a JWT token, optionally enforcing its `type` claim."""
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if expected_type is not None and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected token type '{expected_type}'")
    return payload


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode a JWT and explicitly require `type == 'access'`."""
    return decode_token(token, expected_type="access")


def decode_refresh_token(token: str) -> dict[str, Any]:
    """Decode a JWT and explicitly require `type == 'refresh'`."""
    return decode_token(token, expected_type="refresh")


class SlidingWindowRateLimiter:
    """Bounded in-memory sliding-window rate limiter with TTL pruning."""

    # shortcut: in-memory limiter is per-process; move counters to Redis INCR/EXPIRE for multi-worker scaling.
    def __init__(
        self,
        window_seconds: int = 900,
        max_attempts_per_email: int = 5,
        max_attempts_per_ip: int = 30,
        max_keys: int = 10_000,
    ) -> None:
        self.window_seconds = window_seconds
        self.max_attempts_per_email = max_attempts_per_email
        self.max_attempts_per_ip = max_attempts_per_ip
        self.max_keys = max_keys
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()

    def _prune_key(self, key: str, now: float) -> deque[float] | None:
        bucket = self._buckets.get(key)
        if not bucket:
            return None
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if not bucket:
            self._buckets.pop(key, None)
            return None
        self._buckets.move_to_end(key)
        return bucket

    def _record_key(self, key: str, now: float) -> None:
        bucket = self._prune_key(key, now)
        if bucket is None:
            while len(self._buckets) >= self.max_keys:
                self._buckets.popitem(last=False)
            bucket = deque()
            self._buckets[key] = bucket
        bucket.append(now)

    def check(self, ip: str, email: str) -> int | None:
        """Return retry_after_seconds if IP or email limit is exceeded, else None."""
        now = time.monotonic()
        ip_key = f"ip:{ip or 'unknown'}"
        email_key = f"email:{email.strip().lower()}"

        for key, limit in ((email_key, self.max_attempts_per_email), (ip_key, self.max_attempts_per_ip)):
            bucket = self._prune_key(key, now)
            if bucket is not None and len(bucket) >= limit:
                return max(1, int(self.window_seconds - (now - bucket[0])))
        return None

    def record_attempt(self, ip: str, email: str, success: bool) -> None:
        """Record IP attempt and failed email attempt; clear email failure bucket on success."""
        now = time.monotonic()
        ip_key = f"ip:{ip or 'unknown'}"
        email_key = f"email:{email.strip().lower()}"
        self._record_key(ip_key, now)
        if success:
            self._buckets.pop(email_key, None)
        else:
            self._record_key(email_key, now)

    def check_and_record(self, ip: str, email: str) -> int | None:
        """Backward-compatible check + failed attempt recording helper."""
        retry_after = self.check(ip, email)
        if retry_after is not None:
            return retry_after
        self.record_attempt(ip, email, success=False)
        return None

    def reset(self) -> None:
        """Clear all tracked rate-limit buckets."""
        self._buckets.clear()


login_rate_limiter = SlidingWindowRateLimiter()
