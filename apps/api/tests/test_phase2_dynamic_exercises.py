import asyncio
import json
import logging
import uuid
from typing import Any

from fastapi.testclient import TestClient
import httpx
from sqlalchemy import select

from app.core.config import Settings, settings
from app.core.database import AsyncSessionLocal
from app.core.redis import cache_store
from app.main import app
from app.models.generated_exercise import GeneratedExercise
from app.models.progress import LearningMistake


def _register_user(client: TestClient, prefix: str, lang: str = "en") -> tuple[dict, dict[str, str]]:
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@lingua.ai"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!2026",
            "full_name": f"Phase2 {prefix}",
            "active_language_code": lang,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["user"], {"Authorization": f"Bearer {data['tokens']['access_token']}"}


def _gemini_response(payload_dict: dict[str, Any], *, prompt_tokens: int = 120, completion_tokens: int = 240) -> httpx.Response:
    body = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": json.dumps(payload_dict, ensure_ascii=False)}],
                }
            }
        ],
        "usageMetadata": {
            "promptTokenCount": prompt_tokens,
            "candidatesTokenCount": completion_tokens,
            "totalTokenCount": prompt_tokens + completion_tokens,
        },
    }
    return httpx.Response(status_code=200, json=body)


def _mock_httpx_sequence(monkeypatch: Any, responses: list[httpx.Response | Exception], captured_prompts: list[str] | None = None) -> None:
    queue = list(responses)

    class _FakeAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "_FakeAsyncClient":
            return self

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

        async def post(self, url: str, headers: dict[str, str] | None = None, json: dict[str, Any] | None = None) -> httpx.Response:
            if captured_prompts is not None and json:
                captured_prompts.append(json["contents"][0]["parts"][0]["text"])
            nxt = queue.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt

    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)


def _sample_listening_payload(lang: str, suffix: str = "1") -> dict[str, Any]:
    if lang == "zh":
        return {
            "category": "HSK 3.0 Daily Travel",
            "title": f"北京地铁换乘指南 {suffix}",
            "summary_vi": "Hội thoại hướng dẫn đổi tuyến tàu điện ngầm tại Bắc Kinh.",
            "level_code": "HSK 3.0 Band 2",
            "hsk2_equivalent": "HSK 2.0 Level 3",
            "duration_seconds": 36,
            "sentences": [
                {"speaker": "乘客", "start_sec": 0, "end_sec": 8, "text_target": f"请问去天安门怎么换乘地铁？({suffix})", "phonetic": "Qǐngwèn qù Tiān'ānmén zěnme huànchéng dìtiě?", "translation_vi": "Xin hỏi đi Thiên An Môn đổi tàu điện ngầm thế nào?", "acoustic_note_vi": "Âm quặt lưỡi ch."},
                {"speaker": "工作人员", "start_sec": 8, "end_sec": 16, "text_target": "您可以在下一站换乘一号线。", "phonetic": "Nín kěyǐ zài xià yí zhàn huànchéng yī hào xiàn.", "translation_vi": "Bạn có thể đổi sang tuyến số 1 ở trạm kế tiếp.", "acoustic_note_vi": "Biến điệu 一 thành yí."},
                {"speaker": "乘客", "start_sec": 16, "end_sec": 24, "text_target": "谢谢您，请问出口在左边还是右边？", "phonetic": "Xièxie nín, qǐngwèn chūkǒu zài zuǒbiān háishi yòubiān?", "translation_vi": "Cảm ơn bạn, xin hỏi lối ra ở bên trái hay bên phải?", "acoustic_note_vi": "Thanh nhẹ xièxie."},
            ],
            "dictation_blanks": [
                {"sentence_prefix": "请问去天安门怎么", "sentence_suffix": "地铁？", "expected_word": "换乘", "phonetic_hint": "huànchéng", "meaning_vi": "đổi tuyến", "skill_tag": "zh_transit_vocab", "acoustic_reason_vi": "Âm bật hơi ch."},
                {"sentence_prefix": "您可以在", "sentence_suffix": "换乘一号线。", "expected_word": "下一站", "phonetic_hint": "xià yí zhàn", "meaning_vi": "trạm tiếp theo", "skill_tag": "zh_yi_sandhi", "acoustic_reason_vi": "Biến điệu yí."},
            ],
            "quiz_questions": [
                {"question_type": "comprehension", "prompt": "乘客想去哪里？", "options": ["天安门", "火车站", "飞机场", "图书馆"], "correct_answer": "天安门", "skill_tag": "zh_listening_detail", "explanation_vi": "Hành khách hỏi đường đi Thiên An Môn."},
                {"question_type": "tone_or_phoneme_discrimination", "prompt": "Từ '换乘' có thanh điệu nào?", "options": ["Thanh 4 + Thanh 2", "Thanh 1 + Thanh 3", "Thanh 2 + Thanh 4", "Thanh 3 + Thanh 1"], "correct_answer": "Thanh 4 + Thanh 2", "skill_tag": "zh_tone_check", "explanation_vi": "huàn (4) + chéng (2)."},
            ],
            "key_vocabulary": [{"term": "换乘", "phonetic": "huànchéng", "meaning_vi": "đổi tuyến"}],
        }
    return {
        "category": "Workplace Communication",
        "title": f"Project Sync & Deadline Review {suffix}",
        "summary_vi": "Hội thoại đồng bộ tiến độ dự án và điều chỉnh hạn chót bàn giao.",
        "level_code": "B1",
        "duration_seconds": 38,
        "sentences": [
            {"speaker": "Manager", "start_sec": 0, "end_sec": 8, "text_target": f"Good morning, have you finalized the quarterly roadmap yet? ({suffix})", "phonetic": "/ɡʊd ˈmɔːnɪŋ/", "translation_vi": "Chào buổi sáng, bạn đã chốt lộ trình quý chưa?", "acoustic_note_vi": "Linking."},
            {"speaker": "Analyst", "start_sec": 8, "end_sec": 17, "text_target": "Almost done, we are waiting for feedback from the engineering team.", "phonetic": "/ˈɔːlməʊst dʌn/", "translation_vi": "Gần xong rồi, chúng tôi đang đợi phản hồi từ đội kỹ thuật.", "acoustic_note_vi": "Weak form."},
            {"speaker": "Manager", "start_sec": 17, "end_sec": 26, "text_target": "Great, please share the updated schedule before Friday afternoon.", "phonetic": "/ɡreɪt/", "translation_vi": "Tuyệt, hãy chia sẻ lịch cập nhật trước chiều thứ Sáu.", "acoustic_note_vi": "Plosive."},
        ],
        "dictation_blanks": [
            {"sentence_prefix": "have you finalized the quarterly ", "sentence_suffix": " yet?", "expected_word": "roadmap", "phonetic_hint": "/ˈrəʊdmæp/", "meaning_vi": "lộ trình", "skill_tag": "en_compound_noun", "acoustic_reason_vi": "Stress on road."},
            {"sentence_prefix": "we are waiting for ", "sentence_suffix": " from the engineering team.", "expected_word": "feedback", "phonetic_hint": "/ˈfiːdbæk/", "meaning_vi": "phản hồi", "skill_tag": "en_business_lexicon", "acoustic_reason_vi": "Long vowel /i:/."},
        ],
        "quiz_questions": [
            {"question_type": "comprehension", "prompt": "Who are they waiting for?", "options": ["The engineering team", "The marketing agency", "The finance auditor", "The external client"], "correct_answer": "The engineering team", "skill_tag": "en_listening_detail", "explanation_vi": "Analyst states they await engineering feedback."},
            {"question_type": "tone_or_phoneme_discrimination", "prompt": "Where is primary stress in 'roadmap'?", "options": ["First syllable", "Second syllable", "Equal stress", "Unstressed"], "correct_answer": "First syllable", "skill_tag": "en_word_stress", "explanation_vi": "Compound nouns stress the first element."},
        ],
        "key_vocabulary": [{"term": "roadmap", "phonetic": "/ˈrəʊdmæp/", "meaning_vi": "lộ trình"}],
    }


def _sample_speaking_payload(lang: str, suffix: str = "1") -> dict[str, Any]:
    if lang == "zh":
        return {
            "mode": "hskk_speaking",
            "title": f"HSKK 讨论城市公共交通 {suffix}",
            "objective": "Luyện trình bày quan điểm về giao thông công cộng bằng tiếng Trung.",
            "target_level": "HSK 3.0 Band 3",
            "ai_persona": "Lý Lão Sư",
            "opening_line": f"你好！你平时喜欢坐地铁还是坐公交车？({suffix})",
            "opening_line_phonetic": "Nǐ hǎo! Nǐ píngshí xǐhuan zuò dìtiě háishi zuò gōngjiāochē?",
            "opening_line_vi": "Xin chào! Bình thường bạn thích đi tàu điện ngầm hay xe buýt?",
            "cue_card": {"topic_title": "城市交通", "prep_time_seconds": 60, "speak_time_seconds": 120, "bullet_points": ["你常用的交通工具", "优点和缺点"], "exam_note_vi": "Dùng 首先、其次."},
            "sample_utterances": [
                {"label_vi": "Mẫu 1", "spoken_text": "我平时最喜欢坐地铁，因为不仅准时而且很方便。", "phonetic_hint": "Wǒ píngshí zuì xǐhuan zuò dìtiě.", "simulated_audio_note": "Rõ thanh 3."},
                {"label_vi": "Mẫu 2", "spoken_text": "虽然高峰期人有点多，但是地铁不会堵车。", "phonetic_hint": "Suīrán gāofēngqī rén yǒudiǎn duō...", "simulated_audio_note": "Ngữ điệu tự nhiên."},
            ],
            "target_vocabulary": [
                {"term": "地铁", "phonetic": "dìtiě", "meaning_vi": "tàu điện ngầm"},
                {"term": "准时", "phonetic": "zhǔnshí", "meaning_vi": "đúng giờ"},
                {"term": "堵车", "phonetic": "dǔchē", "meaning_vi": "tắc đường"},
            ],
        }
    return {
        "mode": "daily_scenario",
        "title": f"Coffee Shop & Remote Work Setup {suffix}",
        "objective": "Practice ordering and asking about Wi-Fi etiquette naturally.",
        "target_level": "B1",
        "ai_persona": "Liam - Friendly Barista",
        "opening_line": f"Welcome in! What can I brew for you today? ({suffix})",
        "opening_line_phonetic": "/ˈwelkəm ɪn/",
        "opening_line_vi": "Chào mừng bạn! Hôm nay tôi có thể pha món gì cho bạn?",
        "cue_card": {"topic_title": "Ordering Coffee", "prep_time_seconds": 30, "speak_time_seconds": 90, "bullet_points": ["Order drink", "Ask for Wi-Fi"], "exam_note_vi": "Polite requests."},
        "sample_utterances": [
            {"label_vi": "Polite", "spoken_text": "Could I get a medium iced americano with oat milk, please?", "phonetic_hint": "/kʊd aɪ ɡet/", "simulated_audio_note": "Rising intonation."},
            {"label_vi": "Follow-up", "spoken_text": "Also, do you have power outlets near the window seats?", "phonetic_hint": "/ˈɔːlsəʊ/", "simulated_audio_note": "Clear /z/."},
        ],
        "target_vocabulary": [
            {"term": "oat milk", "phonetic": "/əʊt mɪlk/", "meaning_vi": "sữa yến mạch"},
            {"term": "power outlet", "phonetic": "/ˈpaʊər ˈaʊtlet/", "meaning_vi": "ổ cắm điện"},
            {"term": "for here or to go", "phonetic": "/fɔːr hɪər/", "meaning_vi": "uống tại chỗ hay mang đi"},
        ],
    }


def _sample_reading_payload(lang: str, suffix: str = "1") -> dict[str, Any]:
    if lang == "zh":
        return {
            "category": "HSK 3.0 Modern Life",
            "level_code": "HSK 3.0 Band 2",
            "hsk2_equivalent": "HSK 2.0 Level 3",
            "title": f"社区图书馆与数字阅读 {suffix}",
            "subtitle_vi": "Thư viện cộng đồng và thói quen đọc sách số.",
            "estimated_minutes": 4,
            "paragraphs_raw": [
                f"现在很多城市新建了现代化的社区图书馆，居民走路十分钟就能到达。({suffix})",
                "虽然电子书非常方便，但是不少年轻人周末仍然喜欢在图书馆安静地看纸质书。",
            ],
            "translations_vi": [
                "Hiện nay nhiều thành phố xây dựng thư viện cộng đồng hiện đại, cư dân đi bộ 10 phút là tới.",
                "Mặc dù sách điện tử rất tiện lợi, nhiều bạn trẻ cuối tuần vẫn thích đọc sách giấy yên tĩnh ở thư viện.",
            ],
            "questions": [
                {"prompt": "居民走路多长时间能到社区图书馆？", "options": ["十分钟", "半小时", "一小时", "五分钟"], "correct_answer": "十分钟", "evidence_quote": "居民走路十分钟就能到达", "explanation_vi": "Đoạn 1 nêu rõ đi bộ 10 phút.", "skill_tag": "zh_read_detail"},
                {"prompt": "年轻人周末喜欢在图书馆做什么？", "options": ["安静地看纸质书", "看电影", "打游戏", "买咖啡"], "correct_answer": "安静地看纸质书", "evidence_quote": "喜欢在图书馆安静地看纸质书", "explanation_vi": "Đoạn 2 nêu rõ.", "skill_tag": "zh_read_inference"},
                {"prompt": "文中提到的另一种阅读方式是什么？", "options": ["电子书", "听广播", "看报纸", "写日记"], "correct_answer": "电子书", "evidence_quote": "虽然电子书非常方便", "explanation_vi": "Đoạn 2 nhắc tới 电子书.", "skill_tag": "zh_read_vocab"},
            ],
            "key_vocabulary": [{"token": "图书馆", "phonetic": "túshūguǎn", "meaning_vi": "thư viện"}],
        }
    return {
        "category": "Science & Society",
        "level_code": "B1",
        "title": f"Urban Micro-Forests Cooling Cities {suffix}",
        "subtitle_vi": "Rừng thu nhỏ giúp làm mát đô thị.",
        "estimated_minutes": 4,
        "paragraphs_raw": [
            f"Urban planners are planting dense micro-forests in small neighborhood lots to lower summer street temperatures. ({suffix})",
            "Because native trees grow rapidly together, these green pockets also restore local bird habitats within three years.",
        ],
        "translations_vi": [
            "Các nhà quy hoạch đang trồng rừng thu nhỏ trong khu dân cư để giảm nhiệt độ mùa hè.",
            "Nhờ cây bản địa phát triển nhanh cùng nhau, mảng xanh này còn phục hồi môi trường sống của chim trong 3 năm.",
        ],
        "questions": [
            {"prompt": "Why are planners planting micro-forests?", "options": ["To lower street temperatures", "To replace public roads", "To build shopping malls", "To grow commercial timber"], "correct_answer": "To lower street temperatures", "evidence_quote": "lower summer street temperatures", "explanation_vi": "Stated in paragraph 1.", "skill_tag": "en_read_purpose"},
            {"prompt": "How soon can bird habitats recover?", "options": ["Within three years", "Within ten years", "Within one month", "After twenty years"], "correct_answer": "Within three years", "evidence_quote": "within three years", "explanation_vi": "Stated in paragraph 2.", "skill_tag": "en_read_detail"},
            {"prompt": "What type of trees are used?", "options": ["Native trees", "Plastic trees", "Desert cacti", "Tropical palms only"], "correct_answer": "Native trees", "evidence_quote": "native trees grow rapidly", "explanation_vi": "Stated in paragraph 2.", "skill_tag": "en_read_vocab"},
        ],
        "key_vocabulary": [{"token": "micro-forests", "phonetic": "/ˈmaɪkrəʊ ˈfɒrɪsts/", "meaning_vi": "rừng thu nhỏ"}],
    }


def _sample_writing_payload(lang: str, suffix: str = "1") -> dict[str, Any]:
    if lang == "zh":
        return {
            "task_type": "HSK 3.0 Essay",
            "title": f"我最喜欢的周末活动 {suffix}",
            "level_code": "HSK 3.0 Band 3",
            "instructions_vi": "Viết đoạn văn ngắn mô tả hoạt động cuối tuần yêu thích.",
            "prompt": f"请介绍你周末通常怎么放松，并说明原因。({suffix})",
            "min_words": 40,
            "max_words": 160,
            "scoring_criteria": ["Task Fulfillment", "Grammar Accuracy", "Vocabulary", "Cohesion"],
            "sample_outline": ["Mở bài: Nêu hoạt động cuối tuần", "Thân bài: Kể chi tiết và cảm nhận"],
            "sample_student_draft": "周末我喜欢去公园跑步。",
        }
    return {
        "task_type": "IELTS Task 2",
        "title": f"Remote Work vs Office Collaboration {suffix}",
        "level_code": "B2",
        "instructions_vi": "Viết bài nghị luận thảo luận ưu nhược điểm của làm việc từ xa.",
        "prompt": f"Discuss the advantages and disadvantages of remote work for young professionals. ({suffix})",
        "min_words": 80,
        "max_words": 260,
        "scoring_criteria": ["Task Response", "Coherence and Cohesion", "Lexical Resource", "Grammar"],
        "sample_outline": ["Introduction: Contextualize remote work", "Body: Flexibility vs isolation"],
        "sample_student_draft": "Remote work saves commuting time.",
    }


def _sample_writing_eval_payload(lang: str) -> dict[str, Any]:
    if lang == "zh":
        return {
            "overall_score_100": 82.0,
            "estimated_band_or_level": "HSK 3.0 Band 4",
            "rubric_scores": {
                "Nội dung": "8.5/10",
                "Ngữ pháp": "8.0/10",
                "Từ vựng": "8.0/10",
                "Mạch lạc": "8.5/10",
            },
            "coach_feedback_vi": "Bài viết rõ ý, cần sửa trật tự câu chữ 把.",
            "corrections": [
                {
                    "original_snippet": "我已经新学的词语把记在笔记本上了",
                    "corrected_snippet": "我已经把新学的词语记在笔记本上了",
                    "mistake_type": "word_order",
                    "category_tag": "zh_ba_sentence_structure",
                    "explanation_vi": "Giới từ 把 đứng trước tân ngữ.",
                }
            ],
            "upgraded_model_version": "我已经把新学的词语认真地记在笔记本上了，每天都会坚持复习。",
            "upgraded_translation_vi": "Tôi đã cẩn thận ghi các từ mới vào sổ tay và kiên trì ôn tập mỗi ngày.",
        }
    return {
        "overall_score_100": 80.5,
        "estimated_band_or_level": "IELTS Band 7.0 (CEFR B2)",
        "rubric_scores": {
            "Task Response": "7.5/9.0",
            "Coherence and Cohesion": "7.5/9.0",
            "Lexical Resource": "7.0/9.0",
            "Grammatical Range and Accuracy": "7.0/9.0",
        },
        "coach_feedback_vi": "Lập luận rõ ràng, cần sửa thì quá khứ đơn với trạng từ yesterday.",
        "corrections": [
            {
                "original_snippet": "yesterday I have passed",
                "corrected_snippet": "yesterday I passed",
                "mistake_type": "grammar",
                "category_tag": "en_past_simple_tense",
                "explanation_vi": "Dùng Past Simple khi có 'yesterday'.",
            }
        ],
        "upgraded_model_version": "Yesterday I passed my speaking assessment after practicing consistently with an AI tutor.",
        "upgraded_translation_vi": "Hôm qua tôi đã vượt qua bài đánh giá nói sau khi luyện tập đều đặn cùng gia sư AI.",
    }


def test_config_resolved_gemini_model_normalization(caplog: Any) -> None:
    with caplog.at_level(logging.WARNING):
        s_deprecated = Settings(GEMINI_MODEL="gemini-2.5-flash")
        assert s_deprecated.resolved_gemini_model == "gemini-3.5-flash-lite"
        # Calling a second time must not emit duplicate warnings
        assert s_deprecated.resolved_gemini_model == "gemini-3.5-flash-lite"
    warnings = [r for r in caplog.records if "gemini-2.5-flash" in r.message]
    assert len(warnings) == 1

    s_empty = Settings(GEMINI_MODEL="   ")
    assert s_empty.resolved_gemini_model == "gemini-3.5-flash-lite"

    s_custom = Settings(GEMINI_MODEL="gemini-3.5-pro")
    assert s_custom.resolved_gemini_model == "gemini-3.5-pro"


def test_gemini_unavailable_returns_503_no_fake_data(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    with TestClient(app) as client:
        _, headers = _register_user(client, "no-key")
        for url, payload in [
            ("/api/v1/skills/listening/generate", {"language_code": "en"}),
            ("/api/v1/voice/generate-scenario", {"language_code": "en"}),
            ("/api/v1/skills/reading/generate", {"language_code": "en"}),
            ("/api/v1/skills/writing/generate", {"language_code": "en"}),
            (
                "/api/v1/skills/writing/evaluate",
                {"task_id": "en_write_ielts_task2_ai_education", "language_code": "en", "user_essay": "This is a sample essay for testing unavailable error."},
            ),
        ]:
            resp = client.post(url, json=payload, headers=headers)
            assert resp.status_code == 503, f"{url} returned {resp.status_code}: {resp.text}"


def test_all_four_skills_generation_persistence_listing_and_grading(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-fake-key-never-logged")
    with TestClient(app) as client:
        for lang in ("en", "zh"):
            user, headers = _register_user(client, f"all4-{lang}", lang=lang)
            uid = uuid.UUID(user["id"])

            # 1. Listening generate -> GET tracks -> submit
            _mock_httpx_sequence(monkeypatch, [_gemini_response(_sample_listening_payload(lang, f"{lang}1"))])
            r_listen = client.post(
                "/api/v1/skills/listening/generate",
                json={"language_code": lang, "force_new": True},
                headers=headers,
            )
            assert r_listen.status_code == 200, r_listen.text
            listen_data = r_listen.json()
            assert listen_data["generation_meta"]["provider"] == "gemini"
            assert listen_data["generation_meta"]["total_tokens"] == 360

            r_tracks = client.get(f"/api/v1/skills/listening/tracks?lang={lang}", headers=headers)
            assert r_tracks.status_code == 200
            assert any(t["track_id"] == listen_data["track_id"] for t in r_tracks.json())

            r_listen_sub = client.post(
                "/api/v1/skills/listening/submit",
                headers=headers,
                json={
                    "track_id": listen_data["track_id"],
                    "dictation_answers": {
                        b["blank_id"]: b["expected_word"] for b in listen_data["dictation_blanks"]
                    },
                    "quiz_answers": {
                        q["question_id"]: q["correct_answer"] for q in listen_data["quiz_questions"]
                    },
                },
            )
            assert r_listen_sub.status_code == 200, r_listen_sub.text
            assert r_listen_sub.json()["score_percent"] == 100.0

            # 2. Speaking generate -> GET scenarios -> POST voice/sessions
            _mock_httpx_sequence(monkeypatch, [_gemini_response(_sample_speaking_payload(lang, f"{lang}1"))])
            r_speak = client.post(
                "/api/v1/voice/generate-scenario",
                json={"language_code": lang, "force_new": True},
                headers=headers,
            )
            assert r_speak.status_code == 200, r_speak.text
            speak_data = r_speak.json()
            assert len(speak_data["sample_utterances"]) >= 2
            assert len(speak_data["target_vocabulary"]) >= 3

            r_scens = client.get(f"/api/v1/voice/scenarios?lang={lang}", headers=headers)
            assert r_scens.status_code == 200
            assert any(s["scenario_id"] == speak_data["scenario_id"] for s in r_scens.json())

            r_sess = client.post(
                "/api/v1/voice/sessions",
                headers=headers,
                json={"language_code": lang, "mode": speak_data["mode"], "scenario_id": speak_data["scenario_id"]},
            )
            assert r_sess.status_code == 201, r_sess.text
            assert r_sess.json()["scenario_title"] == speak_data["title"]

            # 3. Reading generate -> GET passages -> submit
            _mock_httpx_sequence(monkeypatch, [_gemini_response(_sample_reading_payload(lang, f"{lang}1"))])
            r_read = client.post(
                "/api/v1/skills/reading/generate",
                json={"language_code": lang, "force_new": True},
                headers=headers,
            )
            assert r_read.status_code == 200, r_read.text
            read_data = r_read.json()
            assert len(read_data["segmented_tokens"]) == len(read_data["paragraphs_raw"])

            r_passages = client.get(f"/api/v1/skills/reading/passages?lang={lang}", headers=headers)
            assert r_passages.status_code == 200
            assert any(p["passage_id"] == read_data["passage_id"] for p in r_passages.json())

            r_read_sub = client.post(
                "/api/v1/skills/reading/submit",
                headers=headers,
                json={
                    "passage_id": read_data["passage_id"],
                    "answers": {q["question_id"]: q["correct_answer"] for q in read_data["questions"]},
                },
            )
            assert r_read_sub.status_code == 200, r_read_sub.text
            assert r_read_sub.json()["score_percent"] == 100.0

            # 4. Writing generate -> GET catalog -> evaluate
            _mock_httpx_sequence(monkeypatch, [_gemini_response(_sample_writing_payload(lang, f"{lang}1"))])
            r_write = client.post(
                "/api/v1/skills/writing/generate",
                json={"language_code": lang, "force_new": True},
                headers=headers,
            )
            assert r_write.status_code == 200, r_write.text
            write_data = r_write.json()
            assert write_data["min_words_or_chars"] < write_data["max_words_or_chars"]

            r_wcat = client.get(f"/api/v1/skills/writing/catalog?lang={lang}", headers=headers)
            assert r_wcat.status_code == 200
            assert any(t["task_id"] == write_data["task_id"] for t in r_wcat.json()["tasks"])

            _mock_httpx_sequence(monkeypatch, [_gemini_response(_sample_writing_eval_payload(lang))])
            essay = "我已经新学的词语把记在笔记本上了。" if lang == "zh" else "Yesterday I have passed my test."
            r_eval = client.post(
                "/api/v1/skills/writing/evaluate",
                headers=headers,
                json={"task_id": write_data["task_id"], "language_code": lang, "user_essay": essay},
            )
            assert r_eval.status_code == 200, r_eval.text
            assert len(r_eval.json()["recorded_mistake_tags"]) == 1

            async def _verify_db() -> None:
                async with AsyncSessionLocal() as db:
                    rows = (
                        await db.execute(select(GeneratedExercise).where(GeneratedExercise.user_id == uid))
                    ).scalars().all()
                    assert {r.skill_type for r in rows} == {"listening", "speaking", "reading", "writing"}
                    mistakes = (
                        await db.execute(select(LearningMistake).where(LearningMistake.user_id == uid))
                    ).scalars().all()
                    assert len(mistakes) >= 1

            asyncio.run(_verify_db())


def test_validation_rejection_duplicate_retry_and_cache_bypass(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-fake-key")
    with TestClient(app) as client:
        _, headers = _register_user(client, "val-dup")

        # 1. MCQ correct_answer not in options -> 502
        bad_mcq = _sample_reading_payload("en", "badmcq")
        bad_mcq["questions"][0]["correct_answer"] = "Non-existent Option"
        _mock_httpx_sequence(monkeypatch, [_gemini_response(bad_mcq)])
        r_bad_mcq = client.post("/api/v1/skills/reading/generate", json={"language_code": "en", "force_new": True}, headers=headers)
        assert r_bad_mcq.status_code == 502

        # 2. Missing Hanzi for zh -> 502
        bad_zh = _sample_writing_payload("zh", "nohanzi")
        bad_zh["title"] = "English only title"
        bad_zh["prompt"] = "Write an essay in English only without Chinese."
        _mock_httpx_sequence(monkeypatch, [_gemini_response(bad_zh)])
        r_bad_zh = client.post("/api/v1/skills/writing/generate", json={"language_code": "zh", "force_new": True}, headers=headers)
        assert r_bad_zh.status_code == 502

        # 3. Duplicate content hash retries once with avoid-list and succeeds on unique retry
        unique_topic = f"Topic-{uuid.uuid4().hex[:6]}"
        p1 = _sample_writing_payload("en", "dup1")
        _mock_httpx_sequence(monkeypatch, [_gemini_response(p1)])
        r1 = client.post(
            "/api/v1/skills/writing/generate",
            json={"language_code": "en", "topic": unique_topic},
            headers=headers,
        )
        assert r1.status_code == 200
        first_id = r1.json()["task_id"]

        # Cache hit when force_new=False and exclude_ids=[]
        _mock_httpx_sequence(monkeypatch, [])  # Must NOT call httpx
        r_cached = client.post(
            "/api/v1/skills/writing/generate",
            json={"language_code": "en", "topic": unique_topic},
            headers=headers,
        )
        assert r_cached.status_code == 200
        assert r_cached.json()["task_id"] == first_id
        assert r_cached.json()["generation_meta"]["cached"] is True

        # exclude_ids triggers fresh Gemini call; duplicate p1 triggers 1 retry with p2
        prompts: list[str] = []
        p2 = _sample_writing_payload("en", "unique2")
        _mock_httpx_sequence(monkeypatch, [_gemini_response(p1), _gemini_response(p2)], captured_prompts=prompts)
        r_fresh = client.post(
            "/api/v1/skills/writing/generate",
            json={"language_code": "en", "topic": unique_topic, "exclude_ids": [first_id]},
            headers=headers,
        )
        assert r_fresh.status_code == 200
        assert r_fresh.json()["task_id"] != first_id
        assert len(prompts) == 2
        assert p1["title"] in prompts[1]


def test_bounded_retry_and_quota_limit(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-fake-key")
    monkeypatch.setattr(settings, "GEMINI_MAX_RETRIES", 2)
    monkeypatch.setattr(settings, "GEMINI_DAILY_QUOTA_PER_USER", 2)

    async def _fast_sleep(_delay: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", _fast_sleep)

    with TestClient(app) as client:
        _, headers = _register_user(client, "retry-quota")

        # 1. Transient 503 x2 then 200 on 3rd attempt (1 quota unit consumed)
        _mock_httpx_sequence(
            monkeypatch,
            [
                httpx.Response(status_code=503, json={"error": "overloaded"}),
                httpx.Response(status_code=503, json={"error": "overloaded"}),
                _gemini_response(_sample_writing_payload("en", "after-retry")),
            ],
        )
        r1 = client.post(
            "/api/v1/skills/writing/generate",
            json={"language_code": "en", "force_new": True},
            headers=headers,
        )
        assert r1.status_code == 200, r1.text

        # 2. Fail fast on 404 (no retry -> consumes 2nd quota unit)
        _mock_httpx_sequence(monkeypatch, [httpx.Response(status_code=404, json={"error": "not found"})])
        r2 = client.post(
            "/api/v1/skills/writing/generate",
            json={"language_code": "en", "force_new": True},
            headers=headers,
        )
        assert r2.status_code == 503

        # 3. Third request exceeds daily quota (2) -> HTTP 429
        _mock_httpx_sequence(monkeypatch, [_gemini_response(_sample_writing_payload("en", "blocked"))])
        r3 = client.post(
            "/api/v1/skills/writing/generate",
            json={"language_code": "en", "force_new": True},
            headers=headers,
        )
        assert r3.status_code == 429
