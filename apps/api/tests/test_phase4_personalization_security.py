import asyncio
from datetime import datetime, timedelta, timezone
import json
import uuid
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.redis import cache_store
from app.core.security import check_rate_limit, reset_rate_limiters
from app.main import app
from app.models.progress import ExerciseAttempt, LearningMistake, SkillAssessment
from app.models.vocabulary import UserVocabulary


def _register_user(client: TestClient, prefix: str, lang: str = "en") -> tuple[dict, str, str]:
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@lingua.ai"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!2026",
            "full_name": f"Phase4A {prefix}",
            "active_language_code": lang,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["user"], data["tokens"]["access_token"], data["tokens"]["refresh_token"]


def _reading_gemini_response(suffix: str) -> httpx.Response:
    payload = {
        "category": "Science & Society",
        "level_code": "B1",
        "title": f"Urban Green Mobility {suffix}",
        "subtitle_vi": "Bài đọc về giao thông xanh tại các đô thị hiện đại.",
        "estimated_minutes": 4,
        "paragraphs_raw": [
            f"Cities are investing in electric buses and shaded cycling lanes ({suffix}).",
            "Commuters switch to public transit when routes are reliable and frequent.",
        ],
        "translations_vi": [
            "Các thành phố đang đầu tư vào xe buýt điện và làn xe đạp có bóng mát.",
            "Người đi làm chuyển sang giao thông công cộng khi tuyến đường đáng tin cậy.",
        ],
        "questions": [
            {
                "prompt": "Why do commuters switch to public transit?",
                "options": [
                    "When routes are reliable and frequent",
                    "Because roads are closed permanently",
                    "When tickets are only paper",
                    "Because cycling is illegal",
                ],
                "correct_answer": "When routes are reliable and frequent",
                "evidence_quote": "when routes are reliable and frequent",
                "explanation_vi": "Đoạn 2 nêu rõ lý do chuyển sang giao thông công cộng.",
                "skill_tag": "en_read_detail",
            },
            {
                "prompt": "What are cities investing in?",
                "options": [
                    "Electric buses and shaded cycling lanes",
                    "Underground freight tunnels",
                    "Private highways",
                    "Airports",
                ],
                "correct_answer": "Electric buses and shaded cycling lanes",
                "evidence_quote": "investing in electric buses and shaded cycling lanes",
                "explanation_vi": "Đoạn 1 nêu rõ.",
                "skill_tag": "en_read_purpose",
            },
            {
                "prompt": "Who switches to public transit?",
                "options": ["Commuters", "Tourists", "Pilots", "Farmers"],
                "correct_answer": "Commuters",
                "evidence_quote": "Commuters switch to public transit",
                "explanation_vi": "Đoạn 2 nêu rõ.",
                "skill_tag": "en_read_vocab",
            },
        ],
        "key_vocabulary": [
            {
                "token": "commuters",
                "phonetic": "/kəˈmjuːtərz/",
                "meaning_vi": "người đi làm hàng ngày",
            }
        ],
    }
    body = {
        "candidates": [{"content": {"parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}}],
        "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 140, "totalTokenCount": 230},
    }
    return httpx.Response(status_code=200, json=body)


def test_new_user_has_honest_zero_metrics_and_real_weekly_activity() -> None:
    """Brand-new user starts with 0 XP, 0 streak, all-zero weekly_series, voice badge locked, and 0.0 skill scores."""
    with TestClient(app) as client:
        _user, access, _refresh = _register_user(client, "honest-new")
        headers = {"Authorization": f"Bearer {access}"}

        hub_res = client.get("/api/v1/adaptive/hub?lang=en", headers=headers)
        assert hub_res.status_code == 200, hub_res.text
        hub = hub_res.json()

        assert hub["total_xp"] == 0
        assert hub["current_streak_days"] == 0
        assert hub["longest_streak_days"] == 0
        assert hub["today_studied_minutes"] == 0
        assert len(hub["weekly_study_series"]) == 7
        for day_pt in hub["weekly_study_series"]:
            assert day_pt["minutes_studied"] == 0
            assert day_pt["xp_earned"] == 0

        voice_badge = next(b for b in hub["badges"] if b["badge_id"] == "voice_barge_in_master")
        assert voice_badge["unlocked"] is False
        for metric in hub["skill_radar"]:
            assert metric["score"] == 0.0

        dash_res = client.get("/api/v1/dashboard/overview?lang=en", headers=headers)
        assert dash_res.status_code == 200, dash_res.text
        dash = dash_res.json()
        assert dash["total_xp"] == 0
        assert dash["current_streak_days"] == 0
        assert dash["longest_streak_days"] == 0
        assert dash["today_studied_minutes"] == 0
        assert dash["vocab_retention_percent"] == 0.0
        assert dash["due_vocabulary_count"] == dash["due_vocab_count"]
        for metric in dash["skill_radar"]:
            assert metric["score"] == 0.0

        deck_res = client.get("/api/v1/skills/fsrs/deck?lang=en", headers=headers)
        assert deck_res.status_code == 200, deck_res.text
        assert deck_res.json()["average_retention_percent"] == 0.0

        # Complete a voice session -> voice_barge_in_master unlocks and today's weekly_series updates
        sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert sess.status_code == 201
        conv_id = sess.json()["conversation_id"]
        comp = client.post(f"/api/v1/voice/sessions/{conv_id}/complete", headers=headers)
        assert comp.status_code == 200

        hub_after = client.get("/api/v1/adaptive/hub?lang=en", headers=headers).json()
        voice_badge_after = next(
            b for b in hub_after["badges"] if b["badge_id"] == "voice_barge_in_master"
        )
        assert voice_badge_after["unlocked"] is True
        assert hub_after["weekly_study_series"][-1]["xp_earned"] > 0


def test_live_fsrs_retention_zero_unreviewed_and_decays_with_past_review() -> None:
    """FSRS deck returns 0.0 retention before any card is reviewed and decays accurately when last_reviewed_at ages."""
    with TestClient(app) as client:
        user, access, _refresh = _register_user(client, "fsrs-live")
        headers = {"Authorization": f"Bearer {access}"}
        uid = uuid.UUID(user["id"])

        deck_initial = client.get("/api/v1/skills/fsrs/deck?lang=en", headers=headers)
        assert deck_initial.status_code == 200, deck_initial.text
        init_data = deck_initial.json()
        assert init_data["average_retention_percent"] == 0.0

        first_card_id = init_data["cards"][0]["user_vocabulary_id"]
        rev = client.post(
            "/api/v1/skills/fsrs/review",
            headers=headers,
            json={"user_vocabulary_id": first_card_id, "rating": 3, "review_duration_ms": 2000},
        )
        assert rev.status_code == 200, rev.text

        deck_just_reviewed = client.get("/api/v1/skills/fsrs/deck?lang=en", headers=headers).json()
        fresh_ret = deck_just_reviewed["average_retention_percent"]
        assert fresh_ret >= 99.0

        # Age last_reviewed_at by 14 days while keeping stale elapsed_days=0
        async def _age_review() -> None:
            async with AsyncSessionLocal() as db:
                uv = (
                    await db.execute(
                        select(UserVocabulary).where(
                            UserVocabulary.user_id == uid,
                            UserVocabulary.id == uuid.UUID(first_card_id),
                        )
                    )
                ).scalar_one()
                uv.elapsed_days = 0
                uv.last_reviewed_at = datetime.now(timezone.utc) - timedelta(days=14)
                await db.commit()

        asyncio.run(_age_review())

        deck_aged = client.get("/api/v1/skills/fsrs/deck?lang=en", headers=headers).json()
        aged_ret = deck_aged["average_retention_percent"]
        assert aged_ret < fresh_ret
        assert 0.0 < aged_ret < 95.0

        dash = client.get("/api/v1/dashboard/overview?lang=en", headers=headers).json()
        assert 0.0 < dash["vocab_retention_percent"] <= 100.0


def test_dashboard_weak_skill_focus_recommendations_and_blended_assessment() -> None:
    """Dashboard exposes real weak_skill_focus & recommended_actions; failing a lesson never adds free positive points."""
    with TestClient(app) as client:
        user, access, _refresh = _register_user(client, "dash-weak")
        headers = {"Authorization": f"Bearer {access}"}
        uid = uuid.UUID(user["id"])

        async def _seed_weakness() -> None:
            async with AsyncSessionLocal() as db:
                sa = (
                    await db.execute(
                        select(SkillAssessment).where(
                            SkillAssessment.user_id == uid,
                            SkillAssessment.language_code == "en",
                        )
                    )
                ).scalar_one()
                sa.listening_score = 75.0
                sa.speaking_score = 42.0
                sa.reading_score = 80.0
                sa.writing_score = 68.0
                sa.vocabulary_score = 72.0
                sa.grammar_score = 70.0
                sa.current_level_code = "B1"

                db.add(
                    LearningMistake(
                        user_id=uid,
                        language_code="en",
                        mistake_type="grammar",
                        category_tag="en_conditionals",
                        incorrect_input="If I will go, I tell you.",
                        correct_suggestion="If I go, I will tell you.",
                        explanation_vi="Mệnh đề điều kiện loại 1 không dùng 'will' sau 'If'.",
                        context_source="unit_assessment",
                        frequency=3,
                        mastery_score=0.25,
                        priority="high",
                    )
                )
                await db.commit()

        asyncio.run(_seed_weakness())

        dash = client.get("/api/v1/dashboard/overview?lang=en", headers=headers)
        assert dash.status_code == 200, dash.text
        d_json = dash.json()
        assert d_json["weak_skill_focus"] == "speaking"
        assert d_json["vocab_retention_percent"] == 0.0
        assert len(d_json["recommended_actions"]) >= 2
        action_types = {a["action_type"] for a in d_json["recommended_actions"]}
        assert "remediate_mistake" in action_types
        assert "practice_skill" in action_types
        assert d_json["recommended_next_lesson"]["level_code"] == "B1"

        # Failing a lesson with 0% must NOT add free positive points to SkillAssessment
        lesson_id = d_json["recommended_next_lesson"]["lesson_id"]
        lesson_detail = client.get(f"/api/v1/lessons/{lesson_id}", headers=headers).json()
        ex = lesson_detail["exercises"][0]
        sub_fail = client.post(
            f"/api/v1/lessons/{lesson_id}/submit",
            headers=headers,
            json={
                "exercise_id": ex["id"],
                "answers": [{"question_id": q["id"], "user_answer": "wrong"} for q in ex["questions"]],
            },
        )
        assert sub_fail.status_code == 200, sub_fail.text
        assert sub_fail.json()["passed"] is False
        assert sub_fail.json()["xp_awarded"] == 0

        dash_after = client.get("/api/v1/dashboard/overview?lang=en", headers=headers).json()
        assert dash_after["total_xp"] == 0
        # All radar scores remained <= 80.0 (blended downward if touched by exercise skill_focus)
        for metric in dash_after["skill_radar"]:
            assert metric["score"] <= 80.0

        # 0% listening & reading submissions must NOT inflate SkillAssessment scores
        tracks = client.get("/api/v1/skills/listening/tracks?lang=en", headers=headers).json()
        track = tracks[0]
        r_listen_zero = client.post(
            "/api/v1/skills/listening/submit",
            headers=headers,
            json={
                "track_id": track["track_id"],
                "dictation_answers": {b["blank_id"]: "__wrong__" for b in track["dictation_blanks"]},
                "quiz_answers": {q["question_id"]: "__wrong__" for q in track["quiz_questions"]},
            },
        )
        assert r_listen_zero.status_code == 200, r_listen_zero.text
        assert r_listen_zero.json()["score_percent"] == 0.0

        passages = client.get("/api/v1/skills/reading/passages?lang=en", headers=headers).json()
        passage = passages[0]
        r_read_zero = client.post(
            "/api/v1/skills/reading/submit",
            headers=headers,
            json={
                "passage_id": passage["passage_id"],
                "answers": {q["question_id"]: "__wrong__" for q in passage["questions"]},
            },
        )
        assert r_read_zero.status_code == 200, r_read_zero.text
        assert r_read_zero.json()["score_percent"] == 0.0

        async def _verify_non_inflated_scores() -> tuple[float, float]:
            async with AsyncSessionLocal() as db:
                sa = (
                    await db.execute(
                        select(SkillAssessment).where(
                            SkillAssessment.user_id == uid,
                            SkillAssessment.language_code == "en",
                        )
                    )
                ).scalar_one()
                return sa.listening_score, sa.reading_score

        listen_after, read_after = asyncio.run(_verify_non_inflated_scores())
        assert listen_after < 75.0
        assert read_after < 80.0


def test_csrf_middleware_and_hsts_header(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cookie-only POSTs enforce Origin/Referer allowlist; Bearer POSTs bypass CSRF; HSTS set outside development."""
    with TestClient(app) as client:
        _user, access, _refresh = _register_user(client, "csrf")

        # 1) Cross-origin cookie-only POST -> 403
        r_cross = client.post(
            "/api/v1/voice/sessions",
            headers={"Origin": "https://evil.example"},
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert r_cross.status_code == 403
        assert r_cross.json()["detail"] == "CSRF origin validation failed"

        # 2) Cookie-only POST missing both Origin and Referer -> 403
        r_missing = client.post(
            "/api/v1/voice/sessions",
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert r_missing.status_code == 403
        assert r_missing.json()["detail"] == "CSRF origin validation failed"

        # 3) Same-origin cookie-only POST (Origin: http://localhost:3000) -> 201
        r_same = client.post(
            "/api/v1/voice/sessions",
            headers={"Origin": "http://localhost:3000"},
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert r_same.status_code == 201, r_same.text

        # 4) Explicit Authorization: Bearer POST works without Origin/Referer -> 201
        r_bearer = client.post(
            "/api/v1/voice/sessions",
            headers={"Authorization": f"Bearer {access}"},
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert r_bearer.status_code == 201, r_bearer.text

        # 4b) Cookie-auth endpoints (/auth/refresh) STILL enforce CSRF Origin check even with dummy Bearer header
        r_refresh_csrf = client.post(
            "/api/v1/auth/refresh",
            headers={
                "Origin": "https://evil.example",
                "Authorization": "Bearer fake",
            },
        )
        assert r_refresh_csrf.status_code == 403
        assert r_refresh_csrf.json()["detail"] == "CSRF origin validation failed"

        # 5) HSTS omitted in development, present when APP_ENV != 'development'
        r_dev = client.get("/api/v1/health")
        assert "strict-transport-security" not in r_dev.headers

        monkeypatch.setattr(settings, "APP_ENV", "production")
        r_prod = client.get("/api/v1/health")
        assert "strict-transport-security" in r_prod.headers


def test_rate_limiter_register_and_ai_generate_429_plus_redis_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rate limiter enforces 429 on /auth/register burst and /skills/reading/generate burst, and supports Redis INCR/EXPIRE."""
    with TestClient(app) as client:
        # 1) /auth/register burst (30 allowed per IP/min -> 31st returns 429)
        reset_rate_limiters()
        existing_email = f"dup-{uuid.uuid4().hex[:8]}@lingua.ai"
        first = client.post(
            "/api/v1/auth/register",
            json={
                "email": existing_email,
                "password": "StrongPass!2026",
                "full_name": "Burst Seed",
                "active_language_code": "en",
            },
        )
        assert first.status_code == 201

        for _ in range(29):
            res = client.post(
                "/api/v1/auth/register",
                json={
                    "email": existing_email,
                    "password": "StrongPass!2026",
                    "full_name": "Burst Dup",
                    "active_language_code": "en",
                },
            )
            assert res.status_code == 409

        blocked_reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"new-{uuid.uuid4().hex[:8]}@lingua.ai",
                "password": "StrongPass!2026",
                "full_name": "Blocked Reg",
                "active_language_code": "en",
            },
        )
        assert blocked_reg.status_code == 429
        assert int(blocked_reg.headers["retry-after"]) >= 1

        # 2) /skills/reading/generate burst (20 allowed per user/min -> 21st returns 429)
        reset_rate_limiters()
        _user, access, _refresh = _register_user(client, "gen-burst")
        headers = {"Authorization": f"Bearer {access}"}
        monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
        monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-gemini-key")

        class _FakeAsyncClient:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                pass

            async def __aenter__(self) -> "_FakeAsyncClient":
                return self

            async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
                return None

            async def post(self, url: str, headers: dict[str, str] | None = None, json: dict[str, Any] | None = None) -> httpx.Response:
                return _reading_gemini_response(uuid.uuid4().hex[:6])

        monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)

        for idx in range(20):
            r_gen = client.post(
                "/api/v1/skills/reading/generate",
                headers=headers,
                json={"language_code": "en", "topic": f"Topic {idx}", "force_new": True},
            )
            assert r_gen.status_code == 200, r_gen.text

        r_gen_blocked = client.post(
            "/api/v1/skills/reading/generate",
            headers=headers,
            json={"language_code": "en", "topic": "Topic overflow", "force_new": True},
        )
        assert r_gen_blocked.status_code == 429
        assert int(r_gen_blocked.headers["retry-after"]) >= 1

    # 3) Redis INCR/EXPIRE path on check_rate_limit
    class _FakeRedis:
        def __init__(self) -> None:
            self.counts: dict[str, int] = {}
            self.expiries: dict[str, int] = {}

        async def incr(self, key: str) -> int:
            self.counts[key] = self.counts.get(key, 0) + 1
            return self.counts[key]

        async def expire(self, key: str, seconds: int) -> bool:
            self.expiries[key] = seconds
            return True

    fake_redis = _FakeRedis()
    monkeypatch.setattr(cache_store, "_redis_client", fake_redis)

    async def _check_redis() -> None:
        assert await check_rate_limit("unit:redis", max_requests=2, window_seconds=45) is None
        assert await check_rate_limit("unit:redis", max_requests=2, window_seconds=45) is None
        retry = await check_rate_limit("unit:redis", max_requests=2, window_seconds=45)
        assert retry == 45
        assert fake_redis.expiries["rl:unit:redis"] == 45

    asyncio.run(_check_redis())


def test_remedial_generation_per_user_quota_429_and_gatekeeper_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_call_gemini_remedial consumes per-user quota; roadmap returns 429 while gatekeeper falls back cleanly."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-remedial-quota-key")
    monkeypatch.setattr(settings, "GEMINI_DAILY_QUOTA_PER_USER", 1)

    with TestClient(app) as client:
        user, access, _refresh = _register_user(client, "rem-quota")
        headers = {"Authorization": f"Bearer {access}"}
        uid = uuid.UUID(user["id"])

        # 1st remedial generation consumes the user's daily quota (limit=1) -> 200
        r_first = client.post(
            "/api/v1/roadmap/generate-remedial",
            headers=headers,
            json={
                "language_code": "en",
                "skill_tags": ["en_present_simple"],
                "recent_mistake_examples": ["She go to school"],
            },
        )
        assert r_first.status_code == 200, r_first.text
        assert len(r_first.json()["drills"]) >= 1

        # 2nd remedial generation exceeds daily quota -> HTTP 429
        r_second = client.post(
            "/api/v1/roadmap/generate-remedial",
            headers=headers,
            json={
                "language_code": "en",
                "skill_tags": ["en_past_simple"],
                "recent_mistake_examples": ["Yesterday I go"],
            },
        )
        assert r_second.status_code == 429, r_second.text

        # Gatekeeper lesson fail under exhausted quota must NOT crash submission; flags fallback + quota_exceeded
        road = client.get("/api/v1/roadmap?lang=en", headers=headers).json()
        lesson_id = road["levels"][0]["courses"][0]["lessons"][0]["id"]
        lesson_detail = client.get(f"/api/v1/lessons/{lesson_id}", headers=headers).json()
        ex = lesson_detail["exercises"][0]

        sub = client.post(
            f"/api/v1/lessons/{lesson_id}/submit",
            headers=headers,
            json={
                "exercise_id": ex["id"],
                "answers": [{"question_id": q["id"], "user_answer": "__wrong__"} for q in ex["questions"]],
            },
        )
        assert sub.status_code == 200, sub.text
        sub_data = sub.json()
        assert sub_data["passed"] is False
        assert len(sub_data["remedial_drills"]) >= 1
        attempt_id = uuid.UUID(sub_data["attempt_id"])

        async def _verify_attempt_flags() -> dict[str, Any]:
            async with AsyncSessionLocal() as db:
                row = (
                    await db.execute(
                        select(ExerciseAttempt).where(
                            ExerciseAttempt.id == attempt_id,
                            ExerciseAttempt.user_id == uid,
                        )
                    )
                ).scalar_one()
                return dict(row.remedial_payload_json or {})

        remedial_json = asyncio.run(_verify_attempt_flags())
        assert remedial_json.get("fallback") is True
        assert remedial_json.get("quota_exceeded") is True


def test_voice_turn_speaking_score_grounded_and_drops_on_mistakes() -> None:
    """Repeated grammar mistakes or trivial utterances pull speaking_score DOWN; clean turns cap < 90."""
    with TestClient(app) as client:
        user, access, _refresh = _register_user(client, "voice-score-ground", lang="en")
        headers = {"Authorization": f"Bearer {access}"}
        uid = uuid.UUID(user["id"])

        async def _set_speaking_score(target_uid: uuid.UUID, score: float) -> None:
            async with AsyncSessionLocal() as db:
                sa = (
                    await db.execute(
                        select(SkillAssessment).where(
                            SkillAssessment.user_id == target_uid,
                            SkillAssessment.language_code == "en",
                        )
                    )
                ).scalar_one()
                sa.speaking_score = score
                await db.commit()

        async def _get_speaking_score(target_uid: uuid.UUID) -> float:
            async with AsyncSessionLocal() as db:
                sa = (
                    await db.execute(
                        select(SkillAssessment).where(
                            SkillAssessment.user_id == target_uid,
                            SkillAssessment.language_code == "en",
                        )
                    )
                ).scalar_one()
                return sa.speaking_score

        asyncio.run(_set_speaking_score(uid, 80.0))
        sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert sess.status_code == 201
        conv_id = sess.json()["conversation_id"]

        # Repeated turns with grammar mistakes must pull speaking_score DOWN (never +0.5)
        r_turn1 = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={
                "spoken_text": "Yesterday I go to the office early and meet my manager.",
                "audio_duration_ms": 3000,
            },
        )
        assert r_turn1.status_code == 200, r_turn1.text
        score_after_turn1 = asyncio.run(_get_speaking_score(uid))
        assert score_after_turn1 < 80.0

        r_turn2 = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={
                "spoken_text": "Yesterday I go to the office again and meet my manager.",
                "audio_duration_ms": 3000,
            },
        )
        assert r_turn2.status_code == 200, r_turn2.text
        score_after_turn2 = asyncio.run(_get_speaking_score(uid))
        assert score_after_turn2 < score_after_turn1

        # Trivial utterance (< 3 words) pulls score down and caps actual <= 35.0
        r_trivial = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={"spoken_text": "Okay.", "audio_duration_ms": 800},
        )
        assert r_trivial.status_code == 200, r_trivial.text
        score_after_trivial = asyncio.run(_get_speaking_score(uid))
        assert score_after_trivial < score_after_turn2

        # Substantive error-free turn on fresh user (0.0 start) stays honestly bounded < 90.0
        user_clean, access_clean, _ = _register_user(client, "voice-score-clean", lang="en")
        h_clean = {"Authorization": f"Bearer {access_clean}"}
        uid_clean = uuid.UUID(user_clean["id"])
        sess_clean = client.post(
            "/api/v1/voice/sessions",
            headers=h_clean,
            json={"language_code": "en", "mode": "daily_scenario"},
        )
        assert sess_clean.status_code == 201
        r_clean_turn = client.post(
            f"/api/v1/voice/sessions/{sess_clean.json()['conversation_id']}/turn",
            headers=h_clean,
            json={
                "spoken_text": (
                    "Last month I collaborated with our engineering team to launch a real-time "
                    "analytics dashboard for enterprise customers."
                ),
                "audio_duration_ms": 4200,
            },
        )
        assert r_clean_turn.status_code == 200, r_clean_turn.text
        clean_score = asyncio.run(_get_speaking_score(uid_clean))
        assert 60.0 <= clean_score < 90.0
