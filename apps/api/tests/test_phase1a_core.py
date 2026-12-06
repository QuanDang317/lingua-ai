import asyncio
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.curriculum import Lesson
from app.models.progress import LearningProgress, SkillAssessment
from app.seeds.seed_chinese import seed_chinese_curriculum
from app.seeds.seed_english import seed_english_curriculum


def _register_user(client: TestClient, prefix: str) -> tuple[dict, str]:
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@lingua.ai"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!2026",
            "full_name": f"Phase1A {prefix}",
            "active_language_code": "en",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["user"], data["tokens"]["access_token"]


def test_curriculum_all_levels_playable_and_unlocked_by_default() -> None:
    """Every EN & ZH level has >= 1 playable lesson, and all lessons start unlocked."""
    with TestClient(app) as client:
        _user, token = _register_user(client, "open-curr")
        headers = {"Authorization": f"Bearer {token}"}

        for lang, expected_codes in [
            ("en", ["A1", "A2", "B1", "B2", "C1", "C2"]),
            ("zh", ["PINYIN", "HSK3-L1", "HSK3-L2", "HSK3-L3", "HSK3-L4-L6", "HSK3-L7-L9"]),
        ]:
            road = client.get(f"/api/v1/roadmap?lang={lang}", headers=headers)
            assert road.status_code == 200, road.text
            levels = road.json()["levels"]
            assert [lv["code"] for lv in levels] == expected_codes

            for lv in levels:
                assert lv["is_unlocked"] is True
                lessons = [ls for crs in lv["courses"] for ls in crs["lessons"]]
                assert len(lessons) >= 1, f"{lang} level {lv['code']} has no lessons"
                for ls in lessons:
                    assert ls["status"] == "unlocked"

                # Verify first lesson in every level is directly playable
                detail = client.get(f"/api/v1/lessons/{lessons[0]['id']}", headers=headers)
                assert detail.status_code == 200, detail.text
                d_json = detail.json()
                assert d_json["status"] == "unlocked"
                assert len(d_json["contents"]) >= 1
                assert len(d_json["exercises"]) >= 1
                assert len(d_json["exercises"][0]["questions"]) >= 1


def test_seeds_are_idempotent() -> None:
    """Re-running seed_english_curriculum and seed_chinese_curriculum adds no duplicate lessons."""
    async def _run() -> None:
        async with AsyncSessionLocal() as db:
            before_count = (await db.execute(select(func.count(Lesson.id)))).scalar() or 0
            await seed_english_curriculum(db)
            await seed_chinese_curriculum(db)
            await db.commit()
            after_count = (await db.execute(select(func.count(Lesson.id)))).scalar() or 0
            assert after_count == before_count

    asyncio.run(_run())


def test_hskk_mock_exams_available_and_gradable() -> None:
    """Exam center includes HSKK mock exams and scores them on the 0-100 HSKK scale."""
    with TestClient(app) as client:
        _user, token = _register_user(client, "hskk")
        headers = {"Authorization": f"Bearer {token}"}

        ov = client.get("/api/v1/exams/overview?lang=zh", headers=headers)
        assert ov.status_code == 200, ov.text
        mocks = ov.json()["mock_tests"]
        hskk_basic = next((m for m in mocks if m["exam_code"] == "HSKK-BASIC-MOCK"), None)
        assert hskk_basic is not None
        assert any(m["exam_code"] == "HSKK-INTERMEDIATE-MOCK" for m in mocks)

        answers = {
            q["question_id"]: q["correct_answer"]
            for sec in hskk_basic["sections"]
            for q in sec["questions"]
        }
        sub = client.post(
            "/api/v1/exams/submit",
            headers=headers,
            json={
                "mock_test_id": hskk_basic["mock_test_id"],
                "duration_seconds": 300,
                "answers": answers,
            },
        )
        assert sub.status_code == 200, sub.text
        data = sub.json()
        assert data["raw_score_percent"] == 100.0
        assert "HSKK Khẩu ngữ: 100/100" in data["converted_score_display"]


def test_placement_dashboard_sync_legacy_locks_and_fsrs_fields() -> None:
    """Placement uses real ZH codes, dashboard syncs SkillAssessment level, live FSRS, and legacy locks."""
    with TestClient(app) as client:
        user, token = _register_user(client, "sync-dash")
        headers = {"Authorization": f"Bearer {token}"}
        uid = uuid.UUID(user["id"])

        # 1. Placement test on Chinese returns valid seed_chinese ProficiencyLevel.code
        pt_zh = client.get("/api/v1/adaptive/placement-test?lang=zh", headers=headers)
        assert pt_zh.status_code == 200
        zh_qs = pt_zh.json()["questions"]

        # Full score -> HSK3-L3
        sub_high = client.post(
            "/api/v1/adaptive/placement-test/submit",
            headers=headers,
            json={
                "language_code": "zh",
                "answers": {q["question_id"]: q["correct_answer"] for q in zh_qs},
            },
        )
        assert sub_high.status_code == 200
        assert sub_high.json()["assigned_level_code"] == "HSK3-L3"

        # Zero score -> PINYIN
        sub_low = client.post(
            "/api/v1/adaptive/placement-test/submit",
            headers=headers,
            json={"language_code": "zh", "answers": {}},
        )
        assert sub_low.status_code == 200
        assert sub_low.json()["assigned_level_code"] == "PINYIN"

        # Submit English placement -> B1 and verify dashboard current_level_code syncs to B1
        pt_en = client.get("/api/v1/adaptive/placement-test?lang=en", headers=headers)
        assert pt_en.status_code == 200
        en_qs = pt_en.json()["questions"]
        sub_en = client.post(
            "/api/v1/adaptive/placement-test/submit",
            headers=headers,
            json={
                "language_code": "en",
                "answers": {q["question_id"]: q["correct_answer"] for q in en_qs},
            },
        )
        assert sub_en.status_code == 200
        assert sub_en.json()["assigned_level_code"] == "B1"

        # Force legacy 'locked' rows in DB for EN to verify dashboard treats them as unlocked
        async def _force_legacy_locked() -> None:
            async with AsyncSessionLocal() as db:
                rows = (
                    await db.execute(
                        select(LearningProgress).where(
                            LearningProgress.user_id == uid,
                            LearningProgress.language_code == "en",
                        )
                    )
                ).scalars().all()
                for r in rows:
                    r.status = "locked"
                # Also verify invalid SkillAssessment code falls back cleanly
                sa_zh = (
                    await db.execute(
                        select(SkillAssessment).where(
                            SkillAssessment.user_id == uid,
                            SkillAssessment.language_code == "zh",
                        )
                    )
                ).scalar_one()
                sa_zh.current_level_code = "HSK3-L2"
                await db.commit()

        asyncio.run(_force_legacy_locked())

        dash_en = client.get("/api/v1/dashboard/overview?lang=en", headers=headers)
        assert dash_en.status_code == 200, dash_en.text
        d_en = dash_en.json()
        assert d_en["current_level_code"] == "B1"
        assert d_en["recommended_next_lesson"] is not None
        assert d_en["recommended_next_lesson"]["status"] == "unlocked"
        assert d_en["due_vocab_count"] > 0
        assert d_en["due_vocabulary_count"] == d_en["due_vocab_count"]
        assert d_en["vocab_retention_percent"] == 0.0

        dash_zh = client.get("/api/v1/dashboard/overview?lang=zh", headers=headers)
        assert dash_zh.status_code == 200, dash_zh.text
        assert dash_zh.json()["current_level_code"] == "HSK3-L2"
