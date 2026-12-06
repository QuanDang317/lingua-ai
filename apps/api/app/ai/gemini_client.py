"""Central async Gemini REST client with bounded retry, daily per-user quota, and structured JSON parsing."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import re
import time
from typing import Any
import uuid

from fastapi import HTTPException, status
import httpx

from app.core.config import settings
from app.core.redis import cache_store

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
RETRY_BACKOFF_SECONDS = (0.5, 1.2)


class GeminiClientError(HTTPException):
    """Base structured HTTP error raised by GeminiClient."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(status_code=status_code, detail=detail)

    def __str__(self) -> str:
        return str(self.detail)


class GeminiUnavailableError(GeminiClientError):
    """Raised when GEMINI_API_KEY is missing or Gemini upstream is unreachable/failing."""

    def __init__(self, detail: str = "Gemini AI service is currently unavailable.") -> None:
        super().__init__(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=detail)


class GeminiQuotaExceededError(GeminiClientError):
    """Raised when a user exceeds the configured daily Gemini generation quota."""

    def __init__(self, detail: str = "Daily Gemini AI quota exceeded for this user.") -> None:
        super().__init__(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)


class GeminiValidationError(GeminiClientError):
    """Raised when Gemini returns invalid JSON or fails domain quality validation."""

    def __init__(self, detail: str = "Gemini output failed structured validation.") -> None:
        super().__init__(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail)


@dataclass(slots=True)
class GeminiJSONResult:
    data: dict[str, Any]
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    cached: bool = False


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def _parse_gemini_json(raw_text: str) -> Any:
    cleaned = _strip_json_fences(raw_text)
    try:
        return json.loads(cleaned, strict=False)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1], strict=False)
        raise


class GeminiClient:
    """Async Gemini client calling v1beta generateContent with JSON mime type."""

    async def _consume_user_quota(self, user_id: str | uuid.UUID | None) -> None:
        if user_id is None:
            return
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        quota_key = f"gemini:quota:{user_id}:{today_str}"
        limit = settings.GEMINI_DAILY_QUOTA_PER_USER
        count = await cache_store.incr_window(quota_key, window_seconds=86400)
        if count is None:
            # In-memory fallback when Redis is unavailable (single-process asyncio; no await between read/write)
            raw_entry = cache_store._memory_store.get(quota_key)
            now = time.time()
            if raw_entry and (raw_entry[1] is None or now <= raw_entry[1]):
                count = int(raw_entry[0]) + 1
                expires_at = raw_entry[1]
            else:
                count = 1
                expires_at = now + 86400
            cache_store._memory_store[quota_key] = (str(count), expires_at)
        if count > limit:
            raise GeminiQuotaExceededError(
                f"Daily Gemini AI limit reached ({limit} requests/day). Please try again tomorrow."
            )

    async def generate_json(
        self,
        *,
        prompt: str,
        user_id: str | uuid.UUID | None = None,
        system_instruction: str | None = None,
        temperature: float = 0.7,
    ) -> GeminiJSONResult:
        api_key = settings.GEMINI_API_KEY.strip()
        if not api_key:
            raise GeminiUnavailableError(
                "GEMINI_API_KEY is not configured; dynamic AI generation is unavailable."
            )

        await self._consume_user_quota(user_id)

        model_name = settings.resolved_gemini_model
        url = f"{GEMINI_API_BASE}/{model_name}:generateContent"
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": temperature,
            },
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        max_retries = max(0, int(settings.GEMINI_MAX_RETRIES))
        start_perf = time.perf_counter()
        last_error: str = "unknown error"

        async with httpx.AsyncClient(timeout=settings.GEMINI_TIMEOUT_SECONDS) as client:
            for attempt in range(max_retries + 1):
                try:
                    resp = await client.post(
                        url,
                        headers={"x-goog-api-key": api_key},
                        json=payload,
                    )
                except (httpx.TimeoutException, httpx.ConnectError) as exc:
                    last_error = type(exc).__name__
                    logger.warning(
                        "Gemini transient transport error (%s) on attempt %d/%d",
                        last_error,
                        attempt + 1,
                        max_retries + 1,
                    )
                    if attempt < max_retries:
                        delay = RETRY_BACKOFF_SECONDS[min(attempt, len(RETRY_BACKOFF_SECONDS) - 1)]
                        await asyncio.sleep(delay)
                        continue
                    raise GeminiUnavailableError(
                        f"Gemini AI request timed out or failed to connect ({last_error})."
                    ) from exc
                except httpx.HTTPError as exc:
                    raise GeminiUnavailableError(
                        f"Gemini AI HTTP transport error ({type(exc).__name__})."
                    ) from exc

                if resp.status_code in TRANSIENT_STATUS_CODES:
                    last_error = f"HTTP {resp.status_code}"
                    logger.warning(
                        "Gemini transient HTTP %d on attempt %d/%d",
                        resp.status_code,
                        attempt + 1,
                        max_retries + 1,
                    )
                    if attempt < max_retries:
                        delay = RETRY_BACKOFF_SECONDS[min(attempt, len(RETRY_BACKOFF_SECONDS) - 1)]
                        await asyncio.sleep(delay)
                        continue
                    raise GeminiUnavailableError(
                        f"Gemini AI service temporarily unavailable (HTTP {resp.status_code})."
                    )

                if resp.status_code >= 400:
                    logger.error("Gemini non-retryable HTTP %d for model %s", resp.status_code, model_name)
                    raise GeminiUnavailableError(
                        f"Gemini AI provider rejected request (HTTP {resp.status_code})."
                    )

                latency_ms = round((time.perf_counter() - start_perf) * 1000.0, 2)
                try:
                    body = resp.json()
                    candidates = body.get("candidates") or []
                    parts = candidates[0]["content"]["parts"]
                    non_thought_texts = [
                        p["text"]
                        for p in parts
                        if isinstance(p, dict) and not p.get("thought") and isinstance(p.get("text"), str)
                    ]
                    raw_text = "\n".join(non_thought_texts) if non_thought_texts else str(parts[0]["text"])
                    parsed = _parse_gemini_json(raw_text)
                except Exception as exc:
                    finish_reason = (
                        candidates[0].get("finishReason")
                        if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict)
                        else None
                    )
                    logger.warning(
                        "Gemini JSON parse failed (%s, finishReason=%s): %s",
                        type(exc).__name__,
                        finish_reason,
                        exc,
                    )
                    raise GeminiValidationError(
                        f"Gemini returned malformed JSON structure: {type(exc).__name__}"
                    ) from exc

                if not isinstance(parsed, dict):
                    raise GeminiValidationError("Gemini JSON output must be a JSON object.")

                usage = body.get("usageMetadata") or {}
                prompt_tokens = int(usage.get("promptTokenCount") or 0)
                completion_tokens = int(usage.get("candidatesTokenCount") or 0)
                total_tokens = int(usage.get("totalTokenCount") or (prompt_tokens + completion_tokens))

                return GeminiJSONResult(
                    data=parsed,
                    model_name=model_name,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                    cached=False,
                )

        raise GeminiUnavailableError(f"Gemini AI request failed ({last_error}).")


gemini_client = GeminiClient()
