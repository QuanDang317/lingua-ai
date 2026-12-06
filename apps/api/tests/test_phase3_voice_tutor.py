import asyncio
import json
import uuid
from typing import Any

from fastapi.testclient import TestClient
import httpx
from sqlalchemy import select

from app.ai.factory import AIProviderFactory
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.progress import LearningMistake


def _register_user(client: TestClient, prefix: str, lang: str = "en") -> tuple[dict, str, dict[str, str]]:
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@lingua.ai"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass!2026",
            "full_name": f"Phase3A {prefix}",
            "active_language_code": lang,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    token = data["tokens"]["access_token"]
    return data["user"], token, {"Authorization": f"Bearer {token}"}


def _gemini_voice_response(
    *,
    ai_reply_text: str,
    phonetic: str,
    translation_vi: str,
    has_errors: bool = False,
    corrected_text: str = "",
    issues: list[dict[str, Any]] | None = None,
    explanation_vi: str = "Câu trúc câu chuẩn xác.",
    relevance_note: str = "Relevant and polite response.",
    natural_alternatives: list[str] | None = None,
    coaching_tip_vi: str = "Hãy mở rộng thêm ví dụ cụ thể.",
    prompt_tokens: int = 180,
    completion_tokens: int = 95,
) -> httpx.Response:
    payload = {
        "ai_reply_text": ai_reply_text,
        "ai_reply_pinyin_or_ipa": phonetic,
        "ai_reply_translation_vi": translation_vi,
        "grammar_correction": {
            "has_errors": has_errors,
            "corrected_text": corrected_text or ai_reply_text,
            "issues": issues or [],
            "explanation_vi": explanation_vi,
        },
        "semantic_feedback": {
            "relevance_note": relevance_note,
            "natural_alternatives": natural_alternatives or [],
            "coaching_tip_vi": coaching_tip_vi,
        },
    }
    body = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": json.dumps(payload, ensure_ascii=False)}],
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


def _mock_httpx(
    monkeypatch: Any,
    responses: list[httpx.Response | Exception],
    captured_prompts: list[str] | None = None,
    captured_headers: list[dict[str, str]] | None = None,
    delay_seconds: float = 0.0,
) -> None:
    queue = list(responses)

    class _FakeAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "_FakeAsyncClient":
            return self

        async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
            return None

        async def post(
            self,
            url: str,
            headers: dict[str, str] | None = None,
            json: dict[str, Any] | None = None,
        ) -> httpx.Response:
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)
            assert "?key=" not in url
            if captured_headers is not None and headers is not None:
                captured_headers.append(dict(headers))
            if captured_prompts is not None and json is not None:
                captured_prompts.append(json["contents"][0]["parts"][0]["text"])
            nxt = queue.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt

    monkeypatch.setattr(httpx, "AsyncClient", _FakeAsyncClient)


def test_status_summary_and_pronunciation_status_are_honest() -> None:
    summary = AIProviderFactory.status_summary()
    assert summary["gemini_live_available"] is False
    assert summary["voice_pipeline"] == "browser_stt_gemini_llm_browser_tts"
    assert summary["offline_capable"] is False
    assert summary["pronunciation_scoring"] == "UNSUPPORTED"
    assert summary["gemini_model"] == settings.resolved_gemini_model

    with TestClient(app) as client:
        _, _, headers = _register_user(client, "p3a-status")
        r = client.get("/api/v1/voice/pronunciation-status?lang=en", headers=headers)
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "experimental_stub"
        assert data["overall_score"] is None
        assert data["tone_accuracy_score"] is None
        assert data["gemini_live_available"] is False
        assert data["voice_pipeline"] == "browser_stt_gemini_llm_browser_tts"
        assert data["pronunciation_scoring_status"] == "UNSUPPORTED"


def test_voice_turn_returns_4_layer_feedback_and_real_telemetry(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key-never-logged")
    captured_headers: list[dict[str, str]] = []
    _mock_httpx(
        monkeypatch,
        [
            _gemini_voice_response(
                ai_reply_text="I see, so you went to the studio early! What project are you focusing on this week?",
                phonetic="/aɪ siː | səʊ juː went tuː ðə ˈstjuːdiəʊ ˈɜːli/",
                translation_vi="Mình hiểu rồi, vậy bạn đã đến phòng thu sớm! Tuần này bạn đang tập trung vào dự án nào?",
                has_errors=True,
                corrected_text="Yesterday I went to the studio early.",
                issues=[
                    {
                        "original": "Yesterday I go",
                        "corrected": "Yesterday I went",
                        "category_tag": "en_past_simple",
                        "rule_vi": "Dùng quá khứ đơn 'went' với trạng từ 'Yesterday'.",
                    }
                ],
                explanation_vi="Khi có 'Yesterday', động từ 'go' phải chia thành 'went'.",
                relevance_note="Directly answers the interviewer's routine question.",
                natural_alternatives=["Yesterday, I got to the studio ahead of schedule."],
                coaching_tip_vi="Chú ý chia động từ bất quy tắc ở thì quá khứ.",
                prompt_tokens=210,
                completion_tokens=115,
            )
        ],
        captured_headers=captured_headers,
    )

    with TestClient(app) as client:
        _, _, headers = _register_user(client, "p3a-4layer", lang="en")
        r_sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "en", "mode": "ielts_speaking"},
        )
        assert r_sess.status_code == 201
        conv_id = r_sess.json()["conversation_id"]

        r_turn = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={"spoken_text": "Yesterday I go to the studio early.", "audio_duration_ms": 2800},
        )
        assert r_turn.status_code == 200, r_turn.text
        data = r_turn.json()

        assert captured_headers and captured_headers[0].get("x-goog-api-key") == "test-key-never-logged"
        sf = data["structured_feedback"]
        assert sf["transcription"]["text"] == "Yesterday I go to the studio early."
        assert sf["transcription"]["language_code"] == "en"
        assert sf["grammar_correction"]["has_errors"] is True
        assert "went" in sf["grammar_correction"]["corrected_text"]
        assert len(sf["grammar_correction"]["issues"]) >= 1
        assert sf["semantic_feedback"]["natural_alternatives"] == [
            "Yesterday, I got to the studio ahead of schedule."
        ]
        assert sf["pronunciation_assessment"]["status"] == "UNSUPPORTED"
        assert sf["pronunciation_assessment"]["acoustic_dsp_available"] is False
        assert sf["pronunciation_assessment"]["overall_score"] is None

        tel = data["turn_telemetry"]
        assert tel["llm_latency_ms"] >= 0
        assert tel["total_server_ms"] > 0
        assert tel["prompt_tokens"] == 210
        assert tel["completion_tokens"] == 115
        assert tel["total_tokens"] == 325
        assert tel["provider"] == "gemini"
        assert tel["model"] == settings.resolved_gemini_model

        # Baseline compatibility preserved
        assert data["pronunciation_diagnostic"]["assessment_mode"] == "text_heuristic_practice"
        assert data["pronunciation_diagnostic"]["acoustic_dsp_available"] is False


def test_provider_unavailable_and_quota_exceeded_never_return_canned_replies(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")

    with TestClient(app) as client:
        _, token, headers = _register_user(client, "p3a-nokey", lang="zh")
        r_sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "zh", "mode": "hskk_speaking"},
        )
        assert r_sess.status_code == 201
        conv_id = r_sess.json()["conversation_id"]

        # REST returns 503 (never canned reply)
        r_turn = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={"spoken_text": "你好，我今天在学校学习汉语。", "audio_duration_ms": 3000},
        )
        assert r_turn.status_code == 503

        # WS returns clean server.error without crashing connection
        with client.websocket_connect(
            f"/api/v1/voice/ws/{conv_id}",
            subprotocols=["bearer", token],
        ) as ws:
            assert ws.receive_json()["type"] == "server.connected"
            ws.send_json(
                {
                    "type": "client.utterance",
                    "spoken_text": "你好，我今天在学校学习汉语。",
                    "audio_duration_ms": 3000,
                    "client_sent_at_ms": 1700000001234,
                }
            )
            assert ws.receive_json()["type"] == "server.state_change"
            err = ws.receive_json()
            assert err["type"] == "server.error"
            assert err["code"] == "gemini_unavailable"
            assert err["retryable"] is True
            assert err["client_sent_at_ms"] == 1700000001234

            # Connection remains open after server.error
            ws.send_json({"type": "ping"})
            assert ws.receive_json() == {"type": "pong"}

    # Quota exceeded -> 429 on REST
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(settings, "GEMINI_DAILY_QUOTA_PER_USER", 0)
    with TestClient(app) as client:
        _, _, headers2 = _register_user(client, "p3a-quota", lang="en")
        r_sess2 = client.post(
            "/api/v1/voice/sessions",
            headers=headers2,
            json={"language_code": "en", "mode": "free_talk"},
        )
        conv_id2 = r_sess2.json()["conversation_id"]
        r_quota = client.post(
            f"/api/v1/voice/sessions/{conv_id2}/turn",
            headers=headers2,
            json={"spoken_text": "Hello teacher!", "audio_duration_ms": 1500},
        )
        assert r_quota.status_code == 429


def test_active_memory_injection_passes_real_unresolved_mistakes(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    captured_prompts: list[str] = []
    _mock_httpx(
        monkeypatch,
        [
            _gemini_voice_response(
                ai_reply_text="Nice job! Remember to use the measure word 'ben' for books. Which book are you reading?",
                phonetic="Nǐ hǎo!",
                translation_vi="Tốt lắm! Nhớ dùng lượng từ 'běn' cho sách nhé. Bạn đang đọc quyển nào?",
            )
        ],
        captured_prompts=captured_prompts,
    )

    with TestClient(app) as client:
        user, _, headers = _register_user(client, "p3a-memory", lang="zh")
        uid = uuid.UUID(user["id"])

        async def _seed_mistakes() -> None:
            async with AsyncSessionLocal() as db:
                db.add_all(
                    [
                        LearningMistake(
                            user_id=uid,
                            language_code="zh",
                            mistake_type="vocabulary",
                            category_tag="zh_measure_words_active_test",
                            incorrect_input="两个书",
                            correct_suggestion="两本书",
                            explanation_vi="Sách dùng lượng từ 本.",
                            frequency=5,
                            mastery_score=0.25,
                            priority="high",
                        ),
                        LearningMistake(
                            user_id=uid,
                            language_code="zh",
                            mistake_type="grammar",
                            category_tag="zh_resolved_should_skip",
                            incorrect_input="我吃在食堂",
                            correct_suggestion="我在食堂吃",
                            explanation_vi="Resolved already.",
                            frequency=9,
                            mastery_score=0.95,
                            priority="low",
                        ),
                    ]
                )
                await db.commit()

        asyncio.run(_seed_mistakes())

        r_sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "zh", "mode": "free_talk"},
        )
        assert r_sess.status_code == 201
        conv_id = r_sess.json()["conversation_id"]

        r_turn = client.post(
            f"/api/v1/voice/sessions/{conv_id}/turn",
            headers=headers,
            json={"spoken_text": "我喜欢看中国历史书。", "audio_duration_ms": 2200},
        )
        assert r_turn.status_code == 200, r_turn.text
        assert len(captured_prompts) == 1
        assert "zh_measure_words_active_test" in captured_prompts[0]
        assert "zh_resolved_should_skip" not in captured_prompts[0]


def test_ws_partial_vad_barge_in_turn_result_and_zero_turn_vocab(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")

    with TestClient(app) as client:
        user, token, headers = _register_user(client, "p3a-ws", lang="en")

        # 0-turn complete must return suggested_vocabulary == []
        r_empty = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "en", "mode": "daily_scenario"},
        )
        assert r_empty.status_code == 201
        empty_id = r_empty.json()["conversation_id"]
        r_empty_comp = client.post(f"/api/v1/voice/sessions/{empty_id}/complete", headers=headers)
        assert r_empty_comp.status_code == 200
        assert r_empty_comp.json()["suggested_vocabulary"] == []

        # Create active session for WS event checks
        r_sess = client.post(
            "/api/v1/voice/sessions",
            headers=headers,
            json={"language_code": "en", "mode": "daily_scenario"},
        )
        assert r_sess.status_code == 201
        conv_id = r_sess.json()["conversation_id"]

        with client.websocket_connect(
            f"/api/v1/voice/ws/{conv_id}",
            subprotocols=["bearer", token],
        ) as ws:
            conn = ws.receive_json()
            assert conn["type"] == "server.connected"
            assert conn["voice_pipeline"] == "browser_stt_gemini_llm_browser_tts"

            # 1. partial_transcript -> server.partial_ack
            ws.send_json({"type": "client.partial_transcript", "text": "I collabor", "seq": 1})
            pack = ws.receive_json()
            assert pack["type"] == "server.partial_ack"
            assert pack["text"] == "I collabor"
            assert pack["seq"] == 1

            # 2. audio_level -> server.vad_ack with honest acoustic_dsp_available=False
            ws.send_json(
                {"type": "client.audio_level", "rms_level": 0.42, "is_speech": True, "seq": 7, "client_ts_ms": 1000}
            )
            vad = ws.receive_json()
            assert vad["type"] == "server.vad_ack"
            assert vad["acoustic_dsp_available"] is False
            assert vad["is_speech"] is True
            assert vad["seq"] == 7
            assert isinstance(vad["server_ts_ms"], int)

            # 3. barge_in cancels in-flight slow utterance
            _mock_httpx(
                monkeypatch,
                [
                    _gemini_voice_response(
                        ai_reply_text="Should be cancelled before arriving.",
                        phonetic="",
                        translation_vi="",
                    )
                ],
                delay_seconds=0.5,
            )
            ws.send_json(
                {
                    "type": "client.utterance",
                    "spoken_text": "I want to interrupt this turn.",
                    "audio_duration_ms": 1500,
                    "client_sent_at_ms": 555,
                }
            )
            assert ws.receive_json()["type"] == "server.state_change"
            ws.send_json({"type": "client.barge_in"})
            barge = ws.receive_json()
            assert barge["type"] == "server.barge_in_ack"
            assert barge["cancelled_inflight"] is True

            # 4. Normal utterance returns server.turn_result with telemetry + structured_feedback
            _mock_httpx(
                monkeypatch,
                [
                    _gemini_voice_response(
                        ai_reply_text="That collaboration on the analytics dashboard sounds impressive! What metrics did you track?",
                        phonetic="/ðæt kəˌlæbəˈreɪʃən saʊndz ɪmˈpresɪv/",
                        translation_vi="Sự hợp tác trong bảng điều khiển phân tích nghe thật ấn tượng! Bạn đã theo dõi chỉ số nào?",
                        has_errors=False,
                        corrected_text="Last month I collaborated with our engineering team on an analytics dashboard.",
                        natural_alternatives=["Last month I partnered with engineering to ship an analytics dashboard."],
                        prompt_tokens=150,
                        completion_tokens=70,
                    )
                ],
            )
            ws.send_json(
                {
                    "type": "client.utterance",
                    "spoken_text": "Last month I collaborated with our engineering team on an analytics dashboard.",
                    "audio_duration_ms": 3400,
                    "client_sent_at_ms": 1700000009999,
                }
            )
            frames: dict[str, dict[str, Any]] = {}
            while "server.turn_result" not in frames:
                msg = ws.receive_json()
                assert msg["type"] != "server.error", f"Unexpected server.error: {msg}"
                frames[msg["type"]] = msg

            assert "server.tutor_reply" in frames
            assert "server.turn_diagnostic" in frames
            res = frames["server.turn_result"]
            assert res["client_sent_at_ms"] == 1700000009999
            assert res["structured_feedback"]["pronunciation_assessment"]["status"] == "UNSUPPORTED"
            assert res["turn_telemetry"]["total_tokens"] == 220
            assert res["turn_telemetry"]["provider"] == "gemini"

        # Complete session -> suggested_vocabulary comes from real conversation terms (not hardcoded canned list)
        r_comp = client.post(f"/api/v1/voice/sessions/{conv_id}/complete", headers=headers)
        assert r_comp.status_code == 200
        comp_data = r_comp.json()
        terms = {c["term"].lower() for c in comp_data["suggested_vocabulary"]}
        assert len(terms) >= 1
        assert "cross-functional" not in terms
        assert "productive" not in terms
        assert comp_data["structured_feedback"]["pronunciation_assessment"]["status"] == "UNSUPPORTED"
        assert comp_data["turn_telemetry"]["total_tokens"] == 220
