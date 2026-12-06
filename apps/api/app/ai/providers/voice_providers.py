import json
import logging
from typing import Any
import uuid

from app.ai.gemini_client import GeminiValidationError, gemini_client
from app.schemas.voice import (
    PronunciationAssessmentLayer,
    TurnGrammarAndLexicalDiagnostic,
    TurnPronunciationDiagnostic,
    WordOrSyllableAssessment,
)

logger = logging.getLogger(__name__)


class DualPathVoiceEngine:
    """
    Implements LinguaAI's Dual-Path Speaking Practice Engine (Cascaded Gemini Pipeline):
    - Path A (Gemini LLM): Conversational reply using Implicit Recasting + Active Mistake Memory,
      plus structured grammar correction and semantic feedback via GeminiClient.
    - Path B (Deterministic Text Heuristic): Grammar, word-order, and target-text pattern practice
      (no server-side acoustic F0/Whisper DSP grading).
    """

    async def generate_synchronous_tutor_reply(
        self,
        language_code: str,
        mode: str,
        scenario_title: str,
        target_level: str,
        user_text: str,
        injected_mistakes: list[dict[str, Any]],
        grammar_diag: TurnGrammarAndLexicalDiagnostic,
        *,
        user_id: uuid.UUID | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Path A: Generate genuine Gemini conversational response, grammar correction, and semantic feedback."""
        return await self._call_gemini_tutor(
            language_code=language_code,
            mode=mode,
            scenario_title=scenario_title,
            target_level=target_level,
            user_text=user_text,
            injected_mistakes=injected_mistakes,
            grammar_diag=grammar_diag,
            user_id=user_id,
            conversation_history=conversation_history or [],
        )

    async def analyze_turn_dual_path(
        self,
        language_code: str,
        user_text: str,
        audio_duration_ms: int,
    ) -> tuple[TurnPronunciationDiagnostic, TurnGrammarAndLexicalDiagnostic]:
        """Path B: Deterministic text-heuristic grammar, sandhi-rule & pacing analysis."""
        if language_code == "zh":
            return self._analyze_chinese_turn(user_text, audio_duration_ms)
        return self._analyze_english_turn(user_text, audio_duration_ms)

    @staticmethod
    def _compute_text_heuristic_scores(
        token_count: int,
        wpm: int,
        has_mistake: bool,
        target_wpm: int = 125,
    ) -> tuple[float, float, float, float]:
        """Compute deterministic text-practice scores from transcript size, rule matches, and WPM."""
        base_rule = 70.0 if has_mistake else min(96.0, round(78.0 + min(token_count, 18) * 1.0, 1))
        fluency_score = round(max(60.0, min(95.0, 95.0 - abs(wpm - target_wpm) * 0.35)), 1)
        overall_score = round((base_rule + fluency_score) / 2.0, 1)
        return overall_score, base_rule, fluency_score, base_rule

    def _analyze_chinese_turn(
        self, user_text: str, audio_duration_ms: int
    ) -> tuple[TurnPronunciationDiagnostic, TurnGrammarAndLexicalDiagnostic]:
        cleaned = user_text.strip()
        duration_min = max(0.05, audio_duration_ms / 60000.0)
        char_count = max(4, len(cleaned))
        wpm = min(165, max(85, int(char_count / duration_min)))

        # Check specific Mandarin grammar patterns (SVO time/location placement, measure words)
        has_mistake = False
        mistake_type: str | None = None
        category_tag: str | None = None
        recast = cleaned
        upgraded = "我每天都坚持在学校跟老师练习汉语口语。"
        explanation_vi = "Câu nói đúng trật tự ngữ pháp SVO và sử dụng từ vựng HSK chuẩn xác."

        if "学习汉语在" in cleaned or ("学习" in cleaned and cleaned.endswith("今天")) or ("在北京" in cleaned and cleaned.find("学习") < cleaned.find("在北京")):
            has_mistake = True
            mistake_type = "grammar"
            category_tag = "zh_word_order_svo"
            recast = "我今天在学校学习汉语。"
            upgraded = "我今天在学校认真地学习汉语口语。"
            explanation_vi = (
                "Lỗi trật tự câu Tiếng Trung (SVO): Trạng ngữ chỉ thời gian (今天) và địa điểm (在学校/在北京) "
                "bắt buộc phải đặt TRƯỚC động từ chính (学习), không đặt ở cuối câu như tiếng Việt."
            )
        elif "两个汉语书" in cleaned or "两汉语书" in cleaned or "一个书" in cleaned:
            has_mistake = True
            mistake_type = "vocabulary"
            category_tag = "zh_measure_words"
            recast = "我有两本汉语书。"
            upgraded = "我最近买了两本非常实用的HSK汉语书。"
            explanation_vi = (
                "Lỗi Lượng từ (Measure Word): Danh từ '书 (shū - sách)' bắt buộc đi với lượng từ chuyên biệt là '本 (běn)', không dùng '个 (gè)'."
            )
        elif "nǐ hǎo" in cleaned.lower() or "hěn hǎo" in cleaned.lower():
            has_mistake = True
            mistake_type = "tone"
            category_tag = "zh_tone_3_sandhi"
            recast = "你好，我很好，我正在准备HSK考试。"
            upgraded = "老师您好！我最近状态很好，正在积极准备HSK三级考试。"
            explanation_vi = (
                "Lưu ý Biến điệu Thanh 3 (3+3 -> 2+3): Cụm '你好' và '很好' có hai Thanh 3 đi liền nhau nên âm tiết đầu phải đọc thành Thanh 2 ('ní hǎo', 'hén hǎo')."
            )

        overall_pron, rule_score, fluency_score, pattern_score = self._compute_text_heuristic_scores(
            token_count=len(cleaned),
            wpm=wpm,
            has_mistake=has_mistake,
            target_wpm=120,
        )

        # Build deterministic text-heuristic feedback tokens (no acoustic DSP claim)
        tokens: list[WordOrSyllableAssessment] = []
        sandhi_ok = not (has_mistake and category_tag == "zh_tone_3_sandhi")

        if "你好" in cleaned or "很好" in cleaned:
            tokens.append(
                WordOrSyllableAssessment(
                    token="你好 / 很好",
                    expected_phonetic="ní hǎo / hén hǎo (Sandhi 2+3)",
                    observed_phonetic="nǐ hǎo (3+3 rule hint)" if not sandhi_ok else "ní hǎo (2+3)",
                    accuracy_score=rule_score,
                    status="warning" if not sandhi_ok else "good",
                    issue_type="Third Tone Sandhi Rule (3+3 -> 2+3)",
                    tip_vi="Quy tắc biến điệu trên văn bản: âm tiết Thanh 3 đầu tiên đọc nâng thành Thanh 2 trước Thanh 3.",
                )
            )

        if "学习" in cleaned or "汉语" in cleaned:
            tokens.append(
                WordOrSyllableAssessment(
                    token="学习汉语",
                    expected_phonetic="xué xí Hàn yǔ",
                    observed_phonetic="xué xí Hàn yǔ",
                    accuracy_score=rule_score,
                    status="warning" if has_mistake else "good",
                    issue_type="SVO Word Order Check" if has_mistake else None,
                    tip_vi="Tham khảo Pinyin chuẩn: Thanh 2 (xué, xí) và Thanh 4 (Hàn).",
                )
            )

        if "准备" in cleaned or "老师" in cleaned or "吃" in cleaned:
            tokens.append(
                WordOrSyllableAssessment(
                    token="准备 / 老师",
                    expected_phonetic="zhǔn bèi / lǎo shī (Retroflex zh/sh)",
                    observed_phonetic="zhǔn bèi / lǎo shī",
                    accuracy_score=rule_score,
                    status="good",
                    issue_type="Retroflex Initial Reference (zh/ch/sh)",
                    tip_vi="Gợi ý phát âm: giữ đầu lưỡi cong khi đọc âm 'zh' và 'sh'.",
                )
            )

        if not tokens:
            tokens.append(
                WordOrSyllableAssessment(
                    token=cleaned[:6] or "汉语",
                    expected_phonetic="Tham khảo Pinyin 4 thanh điệu",
                    observed_phonetic=cleaned[:12],
                    accuracy_score=rule_score,
                    status="warning" if has_mistake else "good",
                    issue_type=None,
                    tip_vi="Gợi ý luyện tập theo văn bản; dùng giọng mẫu trình duyệt để đối chiếu thanh điệu.",
                )
            )

        pron_diag = TurnPronunciationDiagnostic(
            language="zh",
            assessment_mode="text_heuristic_practice",
            acoustic_dsp_available=False,
            overall_score=overall_pron,
            accuracy_score=rule_score,
            fluency_score=fluency_score,
            prosody_or_tone_score=pattern_score,
            sandhi_or_linking_applied=sandhi_ok,
            summary_vi=(
                "Đánh giá luyện tập theo văn bản & quy tắc ngữ pháp/Pinyin (Text Heuristic Practice — không phải phân tích âm thanh F0/DSP)."
            ),
            tokens=tokens,
        )

        gram_diag = TurnGrammarAndLexicalDiagnostic(
            has_mistake=has_mistake,
            mistake_type=mistake_type,
            category_tag=category_tag,
            original_text=cleaned,
            recast_or_corrected_text=recast,
            upgraded_native_expression=upgraded,
            explanation_vi=explanation_vi,
            fluency_wpm=wpm,
            hesitation_count=1 if has_mistake else 0,
        )
        return pron_diag, gram_diag

    def _analyze_english_turn(
        self, user_text: str, audio_duration_ms: int
    ) -> tuple[TurnPronunciationDiagnostic, TurnGrammarAndLexicalDiagnostic]:
        cleaned = user_text.strip()
        lower = cleaned.lower()
        words = cleaned.split()
        duration_min = max(0.05, audio_duration_ms / 60000.0)
        wpm = min(170, max(95, int((len(words) / duration_min))))

        has_mistake = False
        mistake_type: str | None = None
        category_tag: str | None = None
        recast = cleaned
        upgraded = "I consistently stick to a structured morning routine before commuting to the office."
        explanation_vi = "Cấu trúc câu tự nhiên, chia thì chính xác và sử dụng từ vựng phù hợp ngữ cảnh."

        if ("yesterday" in lower or "last week" in lower or "last night" in lower) and (
            " i go " in f" {lower} " or " i meet " in f" {lower} " or " i have " in f" {lower} "
        ):
            has_mistake = True
            mistake_type = "grammar"
            category_tag = "en_past_simple"
            recast = (
                cleaned.replace(" I go ", " I went ")
                .replace(" i go ", " I went ")
                .replace(" meet ", " met ")
                .replace(" have ", " had ")
            )
            upgraded = "Yesterday, I headed to the office early and had a productive strategy meeting with my client."
            explanation_vi = (
                "Lỗi Thì Quá khứ đơn (Past Simple): Khi có mốc thời gian quá khứ xác định ('Yesterday', 'Last week'), "
                "động từ phải chuyển sang cột 2 bất quy tắc ('go' -> 'went', 'meet' -> 'met')."
            )
        elif (
            "everyone speak " in lower
            or "she go " in lower
            or "he work " in lower
            or "manager schedule " in lower
        ):
            has_mistake = True
            mistake_type = "grammar"
            category_tag = "en_subject_verb_agreement"
            recast = (
                cleaned.replace("Everyone speak", "Everyone speaks")
                .replace("everyone speak", "everyone speaks")
                .replace("She go", "She goes")
                .replace("he work", "he works")
                .replace("manager schedule", "manager schedules")
            )
            upgraded = "Everyone in our cross-functional team communicates fluently in English during daily stand-ups."
            explanation_vi = (
                "Lỗi Hòa hợp Chủ ngữ – Động từ (Subject-Verb Agreement): Chủ ngữ ngôi thứ 3 số ít ('Everyone', 'She', 'He', 'My manager') "
                "bắt buộc chia động từ thêm '-s/-es' ở thì hiện tại đơn."
            )

        overall_pron, rule_score, fluency_score, pattern_score = self._compute_text_heuristic_scores(
            token_count=len(words),
            wpm=wpm,
            has_mistake=has_mistake,
            target_wpm=130,
        )

        tokens: list[WordOrSyllableAssessment] = [
            WordOrSyllableAssessment(
                token=words[0] if words else "Speaking",
                expected_phonetic="/ˈjestərdeɪ/" if "yesterday" in lower else "/kəˈmjuːt/",
                observed_phonetic=words[0] if words else "",
                accuracy_score=rule_score,
                status="good",
                issue_type=None,
                tip_vi="Tham khảo IPA cho từ khóa đầu câu.",
            ),
            WordOrSyllableAssessment(
                token="Grammar & Ending Pattern",
                expected_phonetic="/spiːks/ • /went/",
                observed_phonetic=recast if has_mistake else "Matched text grammar rules",
                accuracy_score=max(55.0, rule_score - 4.0) if has_mistake else rule_score,
                status="warning" if has_mistake else "good",
                issue_type="Verb Form / Ending Pattern" if has_mistake else None,
                tip_vi="Kiểm tra hình thái động từ (quá khứ đơn / chia ngôi thứ 3) trên văn bản câu nói.",
            ),
        ]

        pron_diag = TurnPronunciationDiagnostic(
            language="en",
            assessment_mode="text_heuristic_practice",
            acoustic_dsp_available=False,
            overall_score=overall_pron,
            accuracy_score=rule_score,
            fluency_score=fluency_score,
            prosody_or_tone_score=pattern_score,
            sandhi_or_linking_applied=not has_mistake,
            summary_vi="Đánh giá luyện tập theo văn bản & quy tắc ngữ pháp/IPA tham khảo (Text Heuristic Practice — không phải phân tích âm học DSP).",
            tokens=tokens,
        )

        gram_diag = TurnGrammarAndLexicalDiagnostic(
            has_mistake=has_mistake,
            mistake_type=mistake_type,
            category_tag=category_tag,
            original_text=cleaned,
            recast_or_corrected_text=recast,
            upgraded_native_expression=upgraded,
            explanation_vi=explanation_vi,
            fluency_wpm=wpm,
            hesitation_count=1 if has_mistake else 0,
        )
        return pron_diag, gram_diag

    async def _call_gemini_tutor(
        self,
        language_code: str,
        mode: str,
        scenario_title: str,
        target_level: str,
        user_text: str,
        injected_mistakes: list[dict[str, Any]],
        grammar_diag: TurnGrammarAndLexicalDiagnostic,
        *,
        user_id: uuid.UUID | None = None,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        phonetic_type = "Pinyin with tone marks" if language_code == "zh" else "IPA transcription"
        mistakes_json = json.dumps(injected_mistakes, ensure_ascii=False)
        history_lines = "\n".join(
            f"- {item.get('role', 'user')}: {item.get('text', '')}"
            for item in (conversation_history or [])[-6:]
            if item.get("text")
        )

        recast_instruction = ""
        if grammar_diag.has_mistake and grammar_diag.recast_or_corrected_text:
            recast_core = grammar_diag.recast_or_corrected_text.rstrip("。")
            recast_instruction = (
                f"\nDETECTED RULE ERROR ({grammar_diag.category_tag}): "
                f"Learner said '{user_text}'. Corrected target sentence is '{grammar_diag.recast_or_corrected_text}'. "
                f"You MUST include '{recast_core}' verbatim inside ai_reply_text as an implicit recast, "
                "and set grammar_correction.has_errors=true."
            )

        system_instruction = (
            "You are LinguaAI's native bilingual Voice Tutor (English & Mandarin Chinese) for Vietnamese learners. "
            "Respond concisely (1-2 natural conversational sentences + 1 open follow-up question) in the target language. "
            "Use Implicit Recasting when the learner makes mistakes, and gently reinforce any Active Memory weak points. "
            "NEVER fabricate acoustic, phoneme, F0 pitch, or pronunciation scores. "
            "Return ONLY a valid JSON object matching the requested schema."
        )

        prompt = (
            f"Target Language: {language_code}\n"
            f"Mode: {mode}\n"
            f"Scenario: {scenario_title}\n"
            f"Learner Level: {target_level}\n"
            f"Active Mistake Memory (unresolved user mistakes to watch/reinforce): {mistakes_json}\n"
            f"Recent Conversation History:\n{history_lines or '(Opening turn)'}\n"
            f"{recast_instruction}\n"
            f"Learner's Current Spoken Transcript (from Browser SpeechRecognition): {json.dumps(user_text, ensure_ascii=False)}\n\n"
            "Return a single JSON object with EXACTLY these fields:\n"
            "{\n"
            '  "ai_reply_text": "1-2 natural sentences + 1 follow-up question in target language",\n'
            f'  "ai_reply_pinyin_or_ipa": "{phonetic_type} of ai_reply_text",\n'
            '  "ai_reply_translation_vi": "Natural Vietnamese translation of ai_reply_text",\n'
            '  "grammar_correction": {\n'
            '    "has_errors": true or false,\n'
            '    "corrected_text": "Grammatically correct version of the learner utterance",\n'
            '    "issues": [{"original": "...", "corrected": "...", "category_tag": "snake_case_tag", "rule_vi": "Short Vietnamese explanation"}],\n'
            '    "explanation_vi": "Concise Vietnamese grammar feedback for the learner"\n'
            "  },\n"
            '  "semantic_feedback": {\n'
            '    "relevance_note": "Brief note on meaning, register, and scenario relevance",\n'
            '    "natural_alternatives": ["1-2 more idiomatic native expressions in target language"],\n'
            '    "coaching_tip_vi": "Actionable Vietnamese speaking tip for next turn"\n'
            "  }\n"
            "}"
        )

        res = await gemini_client.generate_json(
            prompt=prompt,
            user_id=user_id,
            system_instruction=system_instruction,
            temperature=0.45,
        )
        data = res.data

        ai_reply_text = str(
            data.get("ai_reply_text") or data.get("transcript_text") or ""
        ).strip()
        if not ai_reply_text:
            raise GeminiValidationError("Gemini voice tutor returned empty ai_reply_text.")

        ai_reply_pinyin_or_ipa = str(
            data.get("ai_reply_pinyin_or_ipa") or data.get("phonetic_annotation") or ""
        ).strip()
        ai_reply_translation_vi = str(
            data.get("ai_reply_translation_vi") or data.get("translation_vi") or ""
        ).strip()

        raw_gc = data.get("grammar_correction")
        gc_dict = raw_gc if isinstance(raw_gc, dict) else {}
        raw_issues = gc_dict.get("issues")
        issues: list[dict[str, Any]] = []
        if isinstance(raw_issues, list):
            for item in raw_issues:
                if isinstance(item, dict):
                    issues.append(
                        {
                            "original": str(item.get("original", "")),
                            "corrected": str(item.get("corrected", "")),
                            "category_tag": item.get("category_tag"),
                            "rule_vi": str(item.get("rule_vi", "")),
                        }
                    )

        has_errors = bool(gc_dict.get("has_errors", False))
        corrected_text = str(gc_dict.get("corrected_text") or user_text).strip()
        explanation_vi = str(gc_dict.get("explanation_vi") or "").strip()

        if grammar_diag.has_mistake:
            has_errors = True
            if not corrected_text or corrected_text == user_text.strip():
                corrected_text = grammar_diag.recast_or_corrected_text
            if not explanation_vi:
                explanation_vi = grammar_diag.explanation_vi
            if not issues:
                issues.append(
                    {
                        "original": grammar_diag.original_text,
                        "corrected": grammar_diag.recast_or_corrected_text,
                        "category_tag": grammar_diag.category_tag,
                        "rule_vi": grammar_diag.explanation_vi,
                    }
                )
        elif not explanation_vi:
            explanation_vi = (
                "Cấu trúc câu đúng ngữ pháp và tự nhiên."
                if not has_errors
                else "Đã phát hiện điểm cần điều chỉnh ngữ pháp trong câu nói."
            )

        grammar_correction = {
            "has_errors": has_errors,
            "corrected_text": corrected_text,
            "issues": issues,
            "explanation_vi": explanation_vi,
        }

        raw_sf = data.get("semantic_feedback")
        sf_dict = raw_sf if isinstance(raw_sf, dict) else {}
        raw_alts = sf_dict.get("natural_alternatives")
        natural_alternatives = (
            [str(a).strip() for a in raw_alts if str(a).strip()][:3]
            if isinstance(raw_alts, list)
            else []
        )
        semantic_feedback = {
            "relevance_note": str(
                sf_dict.get("relevance_note")
                or "Learner response addresses the conversation scenario."
            ).strip(),
            "natural_alternatives": natural_alternatives,
            "coaching_tip_vi": str(
                sf_dict.get("coaching_tip_vi")
                or "Tiếp tục trả lời mở rộng với ví dụ cụ thể ở lượt tiếp theo."
            ).strip(),
        }

        pronunciation_assessment = PronunciationAssessmentLayer().model_dump(mode="json")

        telemetry = {
            "llm_latency_ms": res.latency_ms,
            "prompt_tokens": res.prompt_tokens,
            "completion_tokens": res.completion_tokens,
            "total_tokens": res.total_tokens,
            "provider": "gemini",
            "model": res.model_name,
        }

        return {
            "ai_reply_text": ai_reply_text,
            "ai_reply_pinyin_or_ipa": ai_reply_pinyin_or_ipa,
            "ai_reply_translation_vi": ai_reply_translation_vi,
            "transcript_text": ai_reply_text,
            "phonetic_annotation": ai_reply_pinyin_or_ipa,
            "translation_vi": ai_reply_translation_vi,
            "grammar_correction": grammar_correction,
            "semantic_feedback": semantic_feedback,
            "pronunciation_assessment": pronunciation_assessment,
            "telemetry": telemetry,
        }


dual_path_voice_engine = DualPathVoiceEngine()
