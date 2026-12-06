import asyncio
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
import jwt
import pytest
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from app.ai.factory import AIProviderFactory
from app.core.config import DEFAULT_JWT_SECRET_KEY, Settings, settings
from app.core.database import ACTIVE_DATABASE_URL
from app.core.security import decode_access_token, login_rate_limiter
from app.main import app


def _register_user(client: TestClient, prefix: str) -> tuple[dict, str, str]:
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@lingua.ai"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!2026",
            "full_name": f"Tester {prefix}",
            "active_language_code": "en",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["user"], data["tokens"]["access_token"], data["tokens"]["refresh_token"]


def test_non_dev_config_rejects_default_and_short_jwt_secrets() -> None:
    """Production/staging Settings must reject default or weak/short JWT_SECRET_KEY."""
    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", JWT_SECRET_KEY=DEFAULT_JWT_SECRET_KEY, _env_file=None)

    with pytest.raises(ValidationError):
        Settings(APP_ENV="staging", JWT_SECRET_KEY="too-short-secret", _env_file=None)

    with pytest.raises(ValidationError):
        Settings(APP_ENV="production", JWT_SECRET_KEY="changeme", _env_file=None)

    strong = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY="x" * 32 + "-production-entropy",
        _env_file=None,
    )
    assert strong.APP_ENV == "production"

    dev = Settings(APP_ENV="development", JWT_SECRET_KEY=DEFAULT_JWT_SECRET_KEY, _env_file=None)
    assert dev.APP_ENV == "development"


def test_demo_login_blocked_outside_development(monkeypatch: pytest.MonkeyPatch) -> None:
    """POST /api/v1/auth/demo-login must return 403 whenever APP_ENV != 'development'."""
    with TestClient(app) as client:
        monkeypatch.setattr(settings, "APP_ENV", "production")
        res_prod = client.post("/api/v1/auth/demo-login")
        assert res_prod.status_code == 403
        assert "linguaai_access_token" not in res_prod.cookies

        monkeypatch.setattr(settings, "APP_ENV", "staging")
        res_staging = client.post("/api/v1/auth/demo-login")
        assert res_staging.status_code == 403

        monkeypatch.setattr(settings, "APP_ENV", "development")
        res_dev = client.post("/api/v1/auth/demo-login")
        assert res_dev.status_code == 200
        assert "linguaai_access_token" in res_dev.cookies


def test_websocket_rejects_missing_query_refresh_and_non_owner_before_accept() -> None:
    """WS gateway must reject unauthenticated, ?token=, refresh tokens, and non-owners before accept()."""
    with TestClient(app) as client:
        _owner, owner_access, owner_refresh = _register_user(client, "ws-owner")
        _other, other_access, _other_refresh = _register_user(client, "ws-other")

        # Create a voice session owned by owner
        sess_res = client.post(
            "/api/v1/voice/sessions",
            headers={"Authorization": f"Bearer {owner_access}"},
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert sess_res.status_code == 201, sess_res.text
        conv_id = sess_res.json()["conversation_id"]

        # 1) Reject missing auth before accept
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/api/v1/voice/ws/{conv_id}"):
                pass

        # 2) Reject JWT passed in query string ?token= before accept
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/api/v1/voice/ws/{conv_id}?token={owner_access}"):
                pass

        # 3) Reject refresh token explicitly in security helper, HTTP, and WS
        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token(owner_refresh)

        me_with_refresh = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {owner_refresh}"},
        )
        assert me_with_refresh.status_code == 401

        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"/api/v1/voice/ws/{conv_id}",
                subprotocols=["bearer", owner_refresh],
            ):
                pass

        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"/api/v1/voice/ws/{conv_id}",
                headers={"Authorization": f"Bearer {owner_refresh}"},
            ):
                pass

        # 4) Reject non-owner conversation_id before accept
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"/api/v1/voice/ws/{conv_id}",
                subprotocols=["bearer", other_access],
            ):
                pass

        # 5) Reject unknown conversation_id before accept
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"/api/v1/voice/ws/{uuid.uuid4()}",
                subprotocols=["bearer", owner_access],
            ):
                pass

        # 6) Valid owner via Sec-WebSocket-Protocol succeeds
        with client.websocket_connect(
            f"/api/v1/voice/ws/{conv_id}",
            subprotocols=["bearer", owner_access],
        ) as ws:
            evt = ws.receive_json()
            assert evt["type"] == "server.connected"
            assert evt["conversation_id"] == conv_id


def test_login_rate_limit_429_and_refresh_token_revocation() -> None:
    """Repeated login attempts trigger 429; rotated and logged-out refresh tokens cannot be reused."""
    with TestClient(app) as client:
        user, _access, refresh_1 = _register_user(client, "ratelimit")
        email = user["email"]

        # 1) Refresh token rotation revokes refresh_1
        r_rot = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
        assert r_rot.status_code == 200, r_rot.text
        refresh_2 = r_rot.json()["refresh_token"]
        assert refresh_2 != refresh_1

        # Reusing rotated refresh_1 must fail with 401
        r_replay_1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
        assert r_replay_1.status_code == 401

        # 2) Logout revokes refresh_2
        r_logout = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_2})
        assert r_logout.status_code == 200
        r_replay_2 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
        assert r_replay_2.status_code == 401

        # 3) Login rate limiting enforces 429 after max_attempts_per_email (5)
        login_rate_limiter.reset()
        for _ in range(5):
            r_bad = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "wrong-password"},
            )
            assert r_bad.status_code == 401

        r_limited = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPass!2026"},
        )
        assert r_limited.status_code == 429
        assert int(r_limited.headers["retry-after"]) >= 1


def test_voice_and_dsp_never_fabricate_hardcoded_acoustic_scores() -> None:
    """Voice/TTS/DSP endpoints honestly report stub unavailability or text-heuristic mode (never 88.5/86/91)."""
    async def _check() -> None:
        provider_out = await AIProviderFactory.get_pronunciation_provider().assess_utterance(
            language_code="zh",
            reference_text="你好",
            spoken_transcript="你好",
        )
        assert provider_out["status"] == "experimental_stub"
        assert provider_out["available"] is False
        assert provider_out["overall_score"] is None
        assert provider_out["acoustic_metrics_available"] is False

    asyncio.run(_check())

    with TestClient(app) as client:
        _user, access, _refresh = _register_user(client, "honest-voice")
        headers = {"Authorization": f"Bearer {access}"}

        # /voice/tts returns honest 501 (no Google Translate scraping)
        r_tts = client.get("/api/v1/voice/tts?text=hello&lang=en")
        assert r_tts.status_code == 501
        assert r_tts.json()["status"] == "experimental_stub"
        assert r_tts.json()["available"] is False

        # /voice/pronunciation-status returns honest stub with no fake numeric scores
        r_pron = client.get("/api/v1/voice/pronunciation-status?lang=zh", headers=headers)
        assert r_pron.status_code == 200
        pron_data = r_pron.json()
        assert pron_data["status"] == "experimental_stub"
        assert pron_data["overall_score"] is None
        assert pron_data.get("tone_accuracy_score") is None

        # Start voice session & complete with 0 turns -> 0.0 scores (not fabricated 87.5/86/118)
        r_sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "zh", "mode": "hskk_speaking"},
        )
        assert r_sess.status_code == 201
        conv_id = r_sess.json()["conversation_id"]

        r_empty_rep = client.post(f"/api/v1/voice/sessions/{conv_id}/complete", headers=headers)
        assert r_empty_rep.status_code == 200
        empty_rep = r_empty_rep.json()
        assert empty_rep["assessment_mode"] == "text_heuristic_practice"
        assert empty_rep["acoustic_dsp_available"] is False
        assert empty_rep["overall_score"] == 0.0
        assert empty_rep["pronunciation_or_tone_score"] == 0.0

        # Submit spoken turn -> explicitly labeled text_heuristic_practice with acoustic_dsp_available=False
        r_turn = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={"spoken_text": "你好，我今天在学校学习汉语。", "audio_duration_ms": 3000},
        )
        assert r_turn.status_code == 200
        diag = r_turn.json()["pronunciation_diagnostic"]
        assert diag["assessment_mode"] == "text_heuristic_practice"
        assert diag["acoustic_dsp_available"] is False


def test_open_roadmap_and_assessment_submit_consistency() -> None:
    """Lessons visible as open on /roadmap can also be submitted via /lessons/{id}/submit without 403."""
    with TestClient(app) as client:
        _user, access, _refresh = _register_user(client, "roadmap-open")
        headers = {"Authorization": f"Bearer {access}"}

        r_road = client.get("/api/v1/roadmap?lang=en", headers=headers)
        assert r_road.status_code == 200
        all_lessons = [
            les
            for lvl in r_road.json()["levels"]
            for crs in lvl["courses"]
            for les in crs["lessons"]
        ]
        assert len(all_lessons) >= 2
        # Pick the last lesson (which DB initializes as 'locked' for a new user, yet /roadmap serves as 'unlocked')
        target_lesson = all_lessons[-1]
        assert target_lesson["status"] != "locked"

        r_detail = client.get(f"/api/v1/lessons/{target_lesson['id']}", headers=headers)
        assert r_detail.status_code == 200
        exercises = r_detail.json()["exercises"]
        assert len(exercises) >= 1
        ex = exercises[0]
        r_sub = client.post(
            f"/api/v1/lessons/{target_lesson['id']}/submit",
            headers=headers,
            json={
                "exercise_id": ex["id"],
                "answers": [
                    {"question_id": q["id"], "user_answer": "wrong"}
                    for q in ex["questions"]
                ],
            },
        )
        assert r_sub.status_code == 200, r_sub.text


def test_database_is_isolated_in_memory_and_dev_db_untouched() -> None:
    """Verify tests run strictly against :memory: and never read or modify disk linguaai_dev.db."""
    assert ":memory:" in ACTIVE_DATABASE_URL

    repo_root = Path(__file__).resolve().parents[3]
    db_candidates = [
        repo_root / "linguaai_dev.db",
        repo_root / "apps" / "api" / "linguaai_dev.db",
    ]
    before = {
        p: (p.stat().st_mtime_ns, p.stat().st_size)
        for p in db_candidates
        if p.exists()
    }

    async def _exercise_db() -> None:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            r = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": f"iso-{uuid.uuid4().hex[:8]}@lingua.ai",
                    "password": "StrongPass!2026",
                    "full_name": "Isolation Check",
                    "active_language_code": "zh",
                },
            )
            assert r.status_code == 201

    asyncio.run(_exercise_db())

    for p, prev_stat in before.items():
        assert (p.stat().st_mtime_ns, p.stat().st_size) == prev_stat
