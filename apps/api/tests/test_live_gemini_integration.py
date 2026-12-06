"""Opt-in, strictly quota-capped live Gemini integration tests (MAX_LIVE_REQUESTS = 5)."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
import os
import re
from typing import Any
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.ai.gemini_client import gemini_client
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.generated_exercise import GeneratedExercise

MAX_LIVE_REQUESTS = 5
HANZI_RE = re.compile(r"[\u4e00-\u9fff]")


def _has_real_gemini_key() -> bool:
    key = settings.GEMINI_API_KEY.strip()
    return bool(key) and not key.startswith(("offline-", "test-"))


pytestmark = [
    pytest.mark.live_gemini,
    pytest.mark.skipif(
        os.environ.get("RUN_LIVE_GEMINI_TESTS") != "1" or not _has_real_gemini_key(),
        reason="Opt-in live Gemini tests only (requires RUN_LIVE_GEMINI_TESTS=1 and real GEMINI_API_KEY)",
    ),
]


@pytest.fixture(scope="module", autouse=True)
def enforce_live_request_cap() -> Iterator[None]:
    """Enforce a strict hard cap of MAX_LIVE_REQUESTS across the live test module."""
    original_generate_json = gemini_client.generate_json
    counter = {"count": 0}

    async def _guarded_generate_json(*args: Any, **kwargs: Any) -> Any:
        if counter["count"] >= MAX_LIVE_REQUESTS:
            pytest.fail(
                f"Live Gemini request cap exceeded ({counter['count']}/{MAX_LIVE_REQUESTS})."
            )
        counter["count"] += 1
        return await original_generate_json(*args, **kwargs)

    gemini_client.generate_json = _guarded_generate_json  # type: ignore[method-assign]
    try:
        yield
    finally:
        gemini_client.generate_json = original_generate_json  # type: ignore[method-assign]


def _register_user(client: TestClient, prefix: str, lang: str = "en") -> tuple[dict[str, Any], dict[str, str]]:
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@lingua.ai"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!2026",
            "full_name": f"LiveGemini {prefix}",
            "active_language_code": lang,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["user"], {"Authorization": f"Bearer {data['tokens']['access_token']}"}


def test_live_listening_en_generate_and_persist() -> None:
    with TestClient(app) as client:
        user, headers = _register_user(client, "live-listen", lang="en")
        uid = uuid.UUID(user["id"])

        res = client.post(
            "/api/v1/skills/listening/generate",
            headers=headers,
            json={"language_code": "en", "force_new": True},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        meta = data["generation_meta"]
        assert meta["provider"] == "gemini"
        assert len(data["sentences"]) >= 3
        print(
            f"\n[LIVE listening_en] model={meta['model_name']} latency_ms={meta['latency_ms']} total_tokens={meta['total_tokens']}"
        )

        async def _check_db() -> None:
            async with AsyncSessionLocal() as db:
                row = (
                    await db.execute(
                        select(GeneratedExercise).where(
                            GeneratedExercise.id == data["track_id"],
                            GeneratedExercise.user_id == uid,
                        )
                    )
                ).scalar_one_or_none()
                assert row is not None
                assert row.skill_type == "listening"

        asyncio.run(_check_db())


def test_live_reading_zh_generate_and_hanzi_validation() -> None:
    with TestClient(app) as client:
        _user, headers = _register_user(client, "live-read-zh", lang="zh")

        res = client.post(
            "/api/v1/skills/reading/generate",
            headers=headers,
            json={"language_code": "zh", "force_new": True},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        meta = data["generation_meta"]
        assert HANZI_RE.search(data["title"])
        assert all(HANZI_RE.search(p) for p in data["paragraphs_raw"])
        assert len(data["questions"]) >= 3
        print(
            f"\n[LIVE reading_zh] model={meta['model_name']} latency_ms={meta['latency_ms']} total_tokens={meta['total_tokens']}"
        )


def test_live_writing_eval_en() -> None:
    with TestClient(app) as client:
        _user, headers = _register_user(client, "live-write-en", lang="en")

        res = client.post(
            "/api/v1/skills/writing/evaluate",
            headers=headers,
            json={
                "task_id": "en_write_ielts_task2_ai_education",
                "language_code": "en",
                "user_essay": (
                    "Artificial intelligence helps students practice personalized exercises every day. "
                    "However, yesterday I have noticed that learners still need human teachers for motivation."
                ),
            },
        )
        assert res.status_code == 200, res.text
        data = res.json()
        meta = data["generation_meta"]
        assert len(data["rubric_scores"]) >= 2
        assert len(data["upgraded_model_version"].strip()) >= 20
        print(
            f"\n[LIVE writing_eval_en] model={meta['model_name']} latency_ms={meta['latency_ms']} total_tokens={meta['total_tokens']}"
        )


def test_live_voice_turn_en_and_zh() -> None:
    with TestClient(app) as client:
        _u_en, h_en = _register_user(client, "live-voice-en", lang="en")
        s_en = client.post(
            "/api/v1/voice/sessions",
            headers=h_en,
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert s_en.status_code == 201, s_en.text
        t_en = client.post(
            f"/api/v1/voice/sessions/{s_en.json()['conversation_id']}/turn",
            headers=h_en,
            json={
                "spoken_text": "Yesterday I go to the office early and prepared our project timeline.",
                "audio_duration_ms": 3200,
            },
        )
        assert t_en.status_code == 200, t_en.text
        tel_en = t_en.json()["turn_telemetry"]
        assert t_en.json()["structured_feedback"]["pronunciation_assessment"]["status"] == "UNSUPPORTED"
        print(
            f"\n[LIVE voice_turn_en] model={tel_en['model']} latency_ms={tel_en['llm_latency_ms']} total_tokens={tel_en['total_tokens']}"
        )

        _u_zh, h_zh = _register_user(client, "live-voice-zh", lang="zh")
        s_zh = client.post(
            "/api/v1/voice/sessions",
            headers=h_zh,
            json={"language_code": "zh", "mode": "hskk_speaking"},
        )
        assert s_zh.status_code == 201, s_zh.text
        t_zh = client.post(
            f"/api/v1/voice/sessions/{s_zh.json()['conversation_id']}/turn",
            headers=h_zh,
            json={
                "spoken_text": "我今天在学校学习汉语，还买了两本汉语书。",
                "audio_duration_ms": 3000,
            },
        )
        assert t_zh.status_code == 200, t_zh.text
        tel_zh = t_zh.json()["turn_telemetry"]
        assert t_zh.json()["structured_feedback"]["pronunciation_assessment"]["status"] == "UNSUPPORTED"
        print(
            f"\n[LIVE voice_turn_zh] model={tel_zh['model']} latency_ms={tel_zh['llm_latency_ms']} total_tokens={tel_zh['total_tokens']}"
        )
