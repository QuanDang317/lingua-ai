"""Deterministic offline Gemini REST stub for tests (strictly tests-only, never imported by app/)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import itertools
import json
import re
from typing import Any

import httpx

from app.core.config import settings

_REAL_ASYNC_CLIENT = httpx.AsyncClient
_SEQ_COUNTER = itertools.count(1)


def _extract_prompt_text(req_json: dict[str, Any]) -> str:
    try:
        return str(req_json["contents"][0]["parts"][0]["text"])
    except Exception:
        return ""


def _build_listening_payload(lang: str, seq: int) -> dict[str, Any]:
    if lang == "zh":
        return {
            "category": "HSK 3.0 Daily Travel",
            "title": f"北京地铁换乘指南 #{seq}",
            "summary_vi": "Hội thoại hướng dẫn đổi tuyến tàu điện ngầm tại Bắc Kinh.",
            "level_code": "HSK 3.0 Band 2",
            "hsk2_equivalent": "HSK 2.0 Level 3",
            "duration_seconds": 36,
            "sentences": [
                {
                    "speaker": "乘客",
                    "start_sec": 0,
                    "end_sec": 8,
                    "text_target": f"请问去天安门怎么换乘地铁？({seq})",
                    "phonetic": "Qǐngwèn qù Tiān'ānmén zěnme huànchéng dìtiě?",
                    "translation_vi": "Xin hỏi đi Thiên An Môn đổi tàu điện ngầm thế nào?",
                    "acoustic_note_vi": "Âm quặt lưỡi ch.",
                },
                {
                    "speaker": "工作人员",
                    "start_sec": 8,
                    "end_sec": 16,
                    "text_target": "您可以在下一站换乘一号线。",
                    "phonetic": "Nín kěyǐ zài xià yí zhàn huànchéng yī hào xiàn.",
                    "translation_vi": "Bạn có thể đổi sang tuyến số 1 ở trạm kế tiếp.",
                    "acoustic_note_vi": "Biến điệu 一 thành yí.",
                },
                {
                    "speaker": "乘客",
                    "start_sec": 16,
                    "end_sec": 24,
                    "text_target": "谢谢您，请问出口在左边还是右边？",
                    "phonetic": "Xièxie nín, qǐngwèn chūkǒu zài zuǒbiān háishi yòubiān?",
                    "translation_vi": "Cảm ơn bạn, xin hỏi lối ra ở bên trái hay bên phải?",
                    "acoustic_note_vi": "Thanh nhẹ xièxie.",
                },
                {
                    "speaker": "工作人员",
                    "start_sec": 24,
                    "end_sec": 32,
                    "text_target": "出口就在右边，祝您旅途愉快。",
                    "phonetic": "Chūkǒu jiù zài yòubiān, zhù nín lǚtú yúkuài.",
                    "translation_vi": "Lối ra ở ngay bên phải, chúc bạn đi đường vui vẻ.",
                    "acoustic_note_vi": "Phân biệt zh và ch.",
                },
            ],
            "dictation_blanks": [
                {
                    "sentence_prefix": "请问去天安门怎么",
                    "sentence_suffix": "地铁？",
                    "expected_word": "换乘",
                    "phonetic_hint": "huànchéng",
                    "meaning_vi": "đổi tuyến",
                    "skill_tag": "zh_transit_vocab",
                    "acoustic_reason_vi": "Âm bật hơi ch.",
                },
                {
                    "sentence_prefix": "您可以在",
                    "sentence_suffix": "换乘一号线。",
                    "expected_word": "下一站",
                    "phonetic_hint": "xià yí zhàn",
                    "meaning_vi": "trạm tiếp theo",
                    "skill_tag": "zh_yi_sandhi",
                    "acoustic_reason_vi": "Biến điệu yí.",
                },
            ],
            "quiz_questions": [
                {
                    "question_type": "comprehension",
                    "prompt": "乘客想去哪里？",
                    "options": ["天安门", "火车站", "飞机场", "图书馆"],
                    "correct_answer": "天安门",
                    "skill_tag": "zh_listening_detail",
                    "explanation_vi": "Hành khách hỏi đường đi Thiên An Môn.",
                },
                {
                    "question_type": "tone_or_phoneme_discrimination",
                    "prompt": "Từ '换乘' có thanh điệu nào?",
                    "options": ["Thanh 4 + Thanh 2", "Thanh 1 + Thanh 3", "Thanh 2 + Thanh 4", "Thanh 3 + Thanh 1"],
                    "correct_answer": "Thanh 4 + Thanh 2",
                    "skill_tag": "zh_tone_check",
                    "explanation_vi": "huàn (4) + chéng (2).",
                },
            ],
            "key_vocabulary": [
                {"term": "换乘", "phonetic": "huànchéng", "meaning_vi": "đổi tuyến"},
                {"term": "地铁", "phonetic": "dìtiě", "meaning_vi": "tàu điện ngầm"},
                {"term": "出口", "phonetic": "chūkǒu", "meaning_vi": "lối ra"},
            ],
        }

    return {
        "category": "Workplace Communication",
        "title": f"Project Sync & Deadline Review #{seq}",
        "summary_vi": "Hội thoại đồng bộ tiến độ dự án và điều chỉnh hạn chót bàn giao.",
        "level_code": "B1",
        "duration_seconds": 38,
        "sentences": [
            {
                "speaker": "Manager",
                "start_sec": 0,
                "end_sec": 8,
                "text_target": f"Good morning, have you finalized the quarterly roadmap yet? ({seq})",
                "phonetic": "/ɡʊd ˈmɔːnɪŋ/",
                "translation_vi": "Chào buổi sáng, bạn đã chốt lộ trình quý chưa?",
                "acoustic_note_vi": "Linking consonant-vowel.",
            },
            {
                "speaker": "Analyst",
                "start_sec": 8,
                "end_sec": 17,
                "text_target": "Almost done, we are waiting for feedback from the engineering team.",
                "phonetic": "/ˈɔːlməʊst dʌn/",
                "translation_vi": "Gần xong rồi, chúng tôi đang đợi phản hồi từ đội kỹ thuật.",
                "acoustic_note_vi": "Weak form of 'for'.",
            },
            {
                "speaker": "Manager",
                "start_sec": 17,
                "end_sec": 26,
                "text_target": "Great, please share the updated schedule before Friday afternoon.",
                "phonetic": "/ɡreɪt/",
                "translation_vi": "Tuyệt, hãy chia sẻ lịch cập nhật trước chiều thứ Sáu.",
                "acoustic_note_vi": "Clear final /t/.",
            },
            {
                "speaker": "Analyst",
                "start_sec": 26,
                "end_sec": 34,
                "text_target": "Sure, I will send the summary right after our stand-up meeting.",
                "phonetic": "/ʃʊər/",
                "translation_vi": "Chắc chắn rồi, tôi sẽ gửi tóm tắt ngay sau cuộc họp ngắn.",
                "acoustic_note_vi": "Connected speech in 'right after'.",
            },
        ],
        "dictation_blanks": [
            {
                "sentence_prefix": "have you finalized the quarterly ",
                "sentence_suffix": " yet?",
                "expected_word": "roadmap",
                "phonetic_hint": "/ˈrəʊdmæp/",
                "meaning_vi": "lộ trình",
                "skill_tag": "en_compound_noun",
                "acoustic_reason_vi": "Primary stress on 'road'.",
            },
            {
                "sentence_prefix": "we are waiting for ",
                "sentence_suffix": " from the engineering team.",
                "expected_word": "feedback",
                "phonetic_hint": "/ˈfiːdbæk/",
                "meaning_vi": "phản hồi",
                "skill_tag": "en_business_lexicon",
                "acoustic_reason_vi": "Long vowel /i:/.",
            },
        ],
        "quiz_questions": [
            {
                "question_type": "comprehension",
                "prompt": "Who are they waiting for?",
                "options": [
                    "The engineering team",
                    "The marketing agency",
                    "The finance auditor",
                    "The external client",
                ],
                "correct_answer": "The engineering team",
                "skill_tag": "en_listening_detail",
                "explanation_vi": "Analyst states they are waiting for engineering feedback.",
            },
            {
                "question_type": "tone_or_phoneme_discrimination",
                "prompt": "Where is primary stress in 'roadmap'?",
                "options": ["First syllable", "Second syllable", "Equal stress", "Unstressed"],
                "correct_answer": "First syllable",
                "skill_tag": "en_word_stress",
                "explanation_vi": "Compound nouns typically stress the first element.",
            },
        ],
        "key_vocabulary": [
            {"term": "roadmap", "phonetic": "/ˈrəʊdmæp/", "meaning_vi": "lộ trình"},
            {"term": "feedback", "phonetic": "/ˈfiːdbæk/", "meaning_vi": "phản hồi"},
            {"term": "schedule", "phonetic": "/ˈʃedjuːl/", "meaning_vi": "lịch trình"},
        ],
    }


def _build_speaking_payload(lang: str, mode: str, seq: int) -> dict[str, Any]:
    if lang == "zh":
        return {
            "mode": mode or "hskk_speaking",
            "title": f"HSKK 城市公共交通讨论 #{seq}",
            "subtitle_vi": "Luyện trình bày quan điểm về giao thông công cộng bằng tiếng Trung.",
            "objective": "Luyện phản xạ nói tự nhiên và dùng từ nối logic trong tiếng Trung.",
            "target_level": "HSK 3.0 Band 3",
            "ai_persona": "Lý Lão Sư",
            "opening_line": f"你好！你平时喜欢坐地铁还是坐公交车？({seq})",
            "opening_line_phonetic": "Nǐ hǎo! Nǐ píngshí xǐhuan zuò dìtiě háishi zuò gōngjiāochē?",
            "opening_line_vi": "Xin chào! Bình thường bạn thích đi tàu điện ngầm hay xe buýt?",
            "cue_card": {
                "topic_title": "城市交通",
                "prep_time_seconds": 60,
                "speak_time_seconds": 120,
                "bullet_points": ["你常用的交通工具", "优点和缺点", "你的建议"],
                "exam_note_vi": "Dùng 首先、其次.",
            },
            "sample_utterances": [
                {
                    "label_vi": "Mẫu 1",
                    "spoken_text": "我平时最喜欢坐地铁，因为不仅准时而且很方便。",
                    "phonetic_hint": "Wǒ píngshí zuì xǐhuan zuò dìtiě.",
                    "simulated_audio_note": "Rõ thanh 3.",
                },
                {
                    "label_vi": "Mẫu 2",
                    "spoken_text": "虽然高峰期人有点多，但是地铁不会堵车。",
                    "phonetic_hint": "Suīrán gāofēngqī rén yǒudiǎn duō.",
                    "simulated_audio_note": "Ngữ điệu tự nhiên.",
                },
            ],
            "target_vocabulary": [
                {"term": "地铁", "phonetic": "dìtiě", "meaning_vi": "tàu điện ngầm"},
                {"term": "准时", "phonetic": "zhǔnshí", "meaning_vi": "đúng giờ"},
                {"term": "堵车", "phonetic": "dǔchē", "meaning_vi": "tắc đường"},
            ],
        }

    return {
        "mode": mode or "daily_scenario",
        "title": f"Coffee Shop & Remote Work Setup #{seq}",
        "subtitle_vi": "Luyện đặt đồ uống và hỏi thông tin Wi-Fi lịch sự bằng tiếng Anh.",
        "objective": "Practice ordering and asking about Wi-Fi etiquette naturally.",
        "target_level": "B1",
        "ai_persona": "Liam - Friendly Barista",
        "opening_line": f"Welcome in! What can I brew for you today? ({seq})",
        "opening_line_phonetic": "/ˈwelkəm ɪn/",
        "opening_line_vi": "Chào mừng bạn! Hôm nay tôi có thể pha món gì cho bạn?",
        "cue_card": {
            "topic_title": "Ordering Coffee",
            "prep_time_seconds": 30,
            "speak_time_seconds": 90,
            "bullet_points": ["Order a drink", "Ask for Wi-Fi", "Confirm seating"],
            "exam_note_vi": "Use polite modal requests.",
        },
        "sample_utterances": [
            {
                "label_vi": "Polite",
                "spoken_text": "Could I get a medium iced americano with oat milk, please?",
                "phonetic_hint": "/kʊd aɪ ɡet/",
                "simulated_audio_note": "Rising polite intonation.",
            },
            {
                "label_vi": "Follow-up",
                "spoken_text": "Also, do you have power outlets near the window seats?",
                "phonetic_hint": "/ˈɔːlsəʊ/",
                "simulated_audio_note": "Clear linking.",
            },
        ],
        "target_vocabulary": [
            {"term": "oat milk", "phonetic": "/əʊt mɪlk/", "meaning_vi": "sữa yến mạch"},
            {"term": "power outlet", "phonetic": "/ˈpaʊər ˈaʊtlet/", "meaning_vi": "ổ cắm điện"},
            {"term": "for here or to go", "phonetic": "/fɔːr hɪər/", "meaning_vi": "uống tại chỗ hay mang đi"},
        ],
    }


def _build_reading_payload(lang: str, seq: int) -> dict[str, Any]:
    if lang == "zh":
        return {
            "category": "HSK 3.0 Modern Life",
            "level_code": "HSK 3.0 Band 2",
            "hsk2_equivalent": "HSK 2.0 Level 3",
            "title": f"社区图书馆与数字阅读 #{seq}",
            "subtitle_vi": "Thư viện cộng đồng và thói quen đọc sách số.",
            "estimated_minutes": 4,
            "paragraphs_raw": [
                f"现在很多城市新建了现代化的社区图书馆，居民走路十分钟就能到达。({seq})",
                "虽然电子书非常方便，但是不少年轻人周末仍然喜欢在图书馆安静地看纸质书。",
            ],
            "translations_vi": [
                "Hiện nay nhiều thành phố xây dựng thư viện cộng đồng hiện đại, cư dân đi bộ 10 phút là tới.",
                "Mặc dù sách điện tử rất tiện lợi, nhiều bạn trẻ cuối tuần vẫn thích đọc sách giấy yên tĩnh ở thư viện.",
            ],
            "questions": [
                {
                    "prompt": "居民走路多长时间能到社区图书馆？",
                    "options": ["十分钟", "半小时", "一小时", "五分钟"],
                    "correct_answer": "十分钟",
                    "evidence_quote": "居民走路十分钟就能到达",
                    "explanation_vi": "Đoạn 1 nêu rõ đi bộ 10 phút.",
                    "skill_tag": "zh_read_detail",
                },
                {
                    "prompt": "年轻人周末喜欢在图书馆做什么？",
                    "options": ["安静地看纸质书", "看电影", "打游戏", "买咖啡"],
                    "correct_answer": "安静地看纸质书",
                    "evidence_quote": "喜欢在图书馆安静地看纸质书",
                    "explanation_vi": "Đoạn 2 nêu rõ.",
                    "skill_tag": "zh_read_inference",
                },
                {
                    "prompt": "文中提到的另一种阅读方式是什么？",
                    "options": ["电子书", "听广播", "看报纸", "写日记"],
                    "correct_answer": "电子书",
                    "evidence_quote": "虽然电子书非常方便",
                    "explanation_vi": "Đoạn 2 nhắc tới 电子书.",
                    "skill_tag": "zh_read_vocab",
                },
            ],
            "key_vocabulary": [
                {"token": "图书馆", "phonetic": "túshūguǎn", "meaning_vi": "thư viện"},
                {"token": "电子书", "phonetic": "diànzǐshū", "meaning_vi": "sách điện tử"},
                {"token": "居民", "phonetic": "jūmín", "meaning_vi": "cư dân"},
                {"token": "方便", "phonetic": "fāngbiàn", "meaning_vi": "thuận tiện"},
                {"token": "周末", "phonetic": "zhōumò", "meaning_vi": "cuối tuần"},
            ],
        }

    return {
        "category": "Science & Society",
        "level_code": "B1",
        "title": f"Urban Micro-Forests Cooling Cities #{seq}",
        "subtitle_vi": "Rừng thu nhỏ giúp làm mát đô thị.",
        "estimated_minutes": 4,
        "paragraphs_raw": [
            f"Urban planners are planting dense micro-forests in small neighborhood lots to lower summer street temperatures. ({seq})",
            "Because native trees grow rapidly together, these green pockets also restore local bird habitats within three years.",
        ],
        "translations_vi": [
            "Các nhà quy hoạch đang trồng rừng thu nhỏ trong khu dân cư để giảm nhiệt độ mùa hè.",
            "Nhờ cây bản địa phát triển nhanh cùng nhau, mảng xanh này còn phục hồi môi trường sống của chim trong 3 năm.",
        ],
        "questions": [
            {
                "prompt": "Why are planners planting micro-forests?",
                "options": [
                    "To lower street temperatures",
                    "To replace public roads",
                    "To build shopping malls",
                    "To grow commercial timber",
                ],
                "correct_answer": "To lower street temperatures",
                "evidence_quote": "lower summer street temperatures",
                "explanation_vi": "Stated in paragraph 1.",
                "skill_tag": "en_read_purpose",
            },
            {
                "prompt": "How soon can bird habitats recover?",
                "options": ["Within three years", "Within ten years", "Within one month", "After twenty years"],
                "correct_answer": "Within three years",
                "evidence_quote": "within three years",
                "explanation_vi": "Stated in paragraph 2.",
                "skill_tag": "en_read_detail",
            },
            {
                "prompt": "What type of trees are used?",
                "options": ["Native trees", "Plastic trees", "Desert cacti", "Tropical palms only"],
                "correct_answer": "Native trees",
                "evidence_quote": "native trees grow rapidly",
                "explanation_vi": "Stated in paragraph 2.",
                "skill_tag": "en_read_vocab",
            },
        ],
        "key_vocabulary": [
            {"token": "micro-forests", "phonetic": "/ˈmaɪkrəʊ ˈfɒrɪsts/", "meaning_vi": "rừng thu nhỏ"},
            {"token": "planners", "phonetic": "/ˈplænərz/", "meaning_vi": "nhà quy hoạch"},
            {"token": "native", "phonetic": "/ˈneɪtɪv/", "meaning_vi": "bản địa"},
            {"token": "habitats", "phonetic": "/ˈhæbɪtæts/", "meaning_vi": "môi trường sống"},
            {"token": "restore", "phonetic": "/rɪˈstɔːr/", "meaning_vi": "phục hồi"},
        ],
    }


def _build_writing_prompt_payload(lang: str, seq: int) -> dict[str, Any]:
    if lang == "zh":
        return {
            "task_type": "HSK 3.0 Essay",
            "title": f"我最喜欢的周末活动 #{seq}",
            "level_code": "HSK 3.0 Band 3",
            "instructions_vi": "Viết đoạn văn ngắn mô tả hoạt động cuối tuần yêu thích.",
            "prompt": f"请介绍你周末通常怎么放松，并说明原因。({seq})",
            "min_words": 40,
            "max_words": 160,
            "scoring_criteria": ["Task Fulfillment", "Grammar Accuracy", "Vocabulary", "Cohesion"],
            "sample_outline": ["Mở bài: Nêu hoạt động cuối tuần", "Thân bài: Kể chi tiết", "Kết bài: Cảm nhận"],
            "sample_student_draft": "周末我喜欢去公园跑步。",
        }

    return {
        "task_type": "IELTS Task 2",
        "title": f"Remote Work vs Office Collaboration #{seq}",
        "level_code": "B2",
        "instructions_vi": "Viết bài nghị luận thảo luận ưu nhược điểm của làm việc từ xa.",
        "prompt": f"Discuss the advantages and disadvantages of remote work for young professionals. ({seq})",
        "min_words": 80,
        "max_words": 260,
        "scoring_criteria": ["Task Response", "Coherence and Cohesion", "Lexical Resource", "Grammar"],
        "sample_outline": ["Introduction: Contextualize remote work", "Body: Flexibility vs isolation", "Conclusion: Balanced view"],
        "sample_student_draft": "Remote work saves commuting time.",
    }


def _build_writing_eval_payload(lang: str) -> dict[str, Any]:
    if lang == "zh":
        return {
            "overall_score_100": 82.0,
            "estimated_band_or_level": "HSK 3.0 Band 4",
            "rubric_scores": {
                "Nội dung": "8.5/10 — Đáp ứng đầy đủ yêu cầu đề bài.",
                "Ngữ pháp": "8.0/10 — Cần chú ý trật tự câu chữ 把.",
                "Từ vựng": "8.0/10 — Từ vựng phù hợp trình độ HSK 3.0.",
                "Mạch lạc": "8.5/10 — Liên kết câu tự nhiên.",
            },
            "coach_feedback_vi": "Bài viết rõ ý, cần sửa trật tự câu chữ 把 để diễn đạt chuẩn xác hơn.",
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
            "Task Response": "7.5 / 9.0 — Trả lời đúng trọng tâm câu hỏi.",
            "Coherence and Cohesion": "7.5 / 9.0 — Bố cục mạch lạc, có từ nối.",
            "Lexical Resource": "7.0 / 9.0 — Từ vựng học thuật khá tốt.",
            "Grammatical Range and Accuracy": "7.0 / 9.0 — Chú ý chia thì quá khứ đơn.",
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
        "upgraded_model_version": (
            "Yesterday I passed my speaking assessment after practicing consistently with an AI tutor every morning."
        ),
        "upgraded_translation_vi": "Hôm qua tôi đã vượt qua bài đánh giá nói sau khi luyện tập đều đặn mỗi sáng cùng gia sư AI.",
    }


def _build_voice_turn_payload(prompt: str) -> dict[str, Any]:
    is_zh = "Target Language: zh" in prompt
    recast_match = re.search(r"Corrected target sentence is '([^']+)'", prompt)
    detected_tag_match = re.search(r"DETECTED RULE ERROR \(([^)]+)\)", prompt)

    if recast_match:
        corrected = recast_match.group(1).strip()
        recast_core = corrected.rstrip("。")
        category_tag = detected_tag_match.group(1).strip() if detected_tag_match else (
            "zh_grammar" if is_zh else "en_grammar"
        )
        if is_zh:
            return {
                "ai_reply_text": f"我明白了，{recast_core}！你每天学习多长时间？",
                "ai_reply_pinyin_or_ipa": "Wǒ míngbai le! Nǐ měitiān xuéxí duō cháng shíjiān?",
                "ai_reply_translation_vi": "Mình hiểu rồi! Mỗi ngày bạn học trong bao lâu?",
                "grammar_correction": {
                    "has_errors": True,
                    "corrected_text": corrected,
                    "issues": [
                        {
                            "original": "câu gốc có lỗi trật tự/từ loại",
                            "corrected": corrected,
                            "category_tag": category_tag,
                            "rule_vi": "Điều chỉnh trật tự thời gian/địa điểm và lượng từ chuẩn tiếng Trung.",
                        }
                    ],
                    "explanation_vi": "Đã tự nhiên nhắc lại mẫu câu chuẩn bằng kỹ thuật Implicit Recasting.",
                },
                "semantic_feedback": {
                    "relevance_note": "Phản hồi đúng chủ đề hội thoại.",
                    "natural_alternatives": ["我今天在学校认真学习汉语。"],
                    "coaching_tip_vi": "Đặt trạng ngữ thời gian và địa điểm trước động từ chính.",
                },
            }
        return {
            "ai_reply_text": f"Got it, {recast_core}. What was the main takeaway from that meeting?",
            "ai_reply_pinyin_or_ipa": "/ɡɒt ɪt | wɒt wəz ðə meɪn ˈteɪkəweɪ/",
            "ai_reply_translation_vi": "Mình hiểu rồi. Điểm chính rút ra từ cuộc họp đó là gì?",
            "grammar_correction": {
                "has_errors": True,
                "corrected_text": corrected,
                "issues": [
                    {
                        "original": "original verb tense",
                        "corrected": corrected,
                        "category_tag": category_tag,
                        "rule_vi": "Chia động từ đúng thì quá khứ hoặc ngôi thứ ba số ít.",
                    }
                ],
                "explanation_vi": "Cần chia đúng hình thái động từ theo mốc thời gian trong câu.",
            },
            "semantic_feedback": {
                "relevance_note": "Directly responds to the conversation prompt.",
                "natural_alternatives": ["Yesterday, I headed into the office early to meet my manager."],
                "coaching_tip_vi": "Chú ý chia động từ bất quy tắc ở thì quá khứ đơn.",
            },
        }

    if is_zh:
        return {
            "ai_reply_text": "太棒了！你最喜欢哪一本中文书？",
            "ai_reply_pinyin_or_ipa": "Tài bàng le! Nǐ zuì xǐhuan nǎ yì běn Zhōngwén shū?",
            "ai_reply_translation_vi": "Tuyệt quá! Bạn thích quyển sách tiếng Trung nào nhất?",
            "grammar_correction": {
                "has_errors": False,
                "corrected_text": "不错，语法很自然。",
                "issues": [],
                "explanation_vi": "Cấu trúc câu đúng ngữ pháp và tự nhiên.",
            },
            "semantic_feedback": {
                "relevance_note": "Trả lời sát ngữ cảnh buổi luyện nói.",
                "natural_alternatives": ["我对中国历史非常感兴趣。"],
                "coaching_tip_vi": "Tiếp tục mở rộng ý bằng cách nêu lý do.",
            },
        }

    return {
        "ai_reply_text": "That sounds well structured! How do you usually prepare for complex meetings?",
        "ai_reply_pinyin_or_ipa": "/ðæt saʊndz wel ˈstrʌktʃərd/",
        "ai_reply_translation_vi": "Nghe rất bài bản! Bạn thường chuẩn bị cho các cuộc họp phức tạp thế nào?",
        "grammar_correction": {
            "has_errors": False,
            "corrected_text": "Great phrasing and natural tense usage.",
            "issues": [],
            "explanation_vi": "Cấu trúc câu chuẩn xác và tự nhiên.",
        },
        "semantic_feedback": {
            "relevance_note": "Relevant and well-paced answer.",
            "natural_alternatives": ["I normally outline the key agenda points beforehand."],
            "coaching_tip_vi": "Thêm một ví dụ cụ thể ở lượt trả lời tiếp theo.",
        },
    }


def _build_remedial_payload(prompt: str) -> dict[str, Any]:
    lang = "zh" if "dạy ngôn ngữ 'zh'" in prompt else "en"
    tags_match = re.search(r"skill_tags:\s*(\[[^\]]*\])", prompt)
    tags: list[str] = []
    if tags_match:
        try:
            raw = tags_match.group(1).replace("'", '"')
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                tags = [str(t) for t in parsed if str(t).strip()]
        except Exception:
            tags = []
    if not tags:
        tags = ["zh_tone_3_sandhi"] if lang == "zh" else ["en_present_simple"]

    drills = []
    for tag in tags:
        if lang == "zh":
            drills.append(
                {
                    "skill_tag": tag,
                    "title_vi": f"Ôn tập chuyên sâu: {tag}",
                    "grammar_or_phonetic_rule_vi": "Đặt thời gian và địa điểm trước động từ; chú ý biến điệu thanh 3.",
                    "practice_question": "Chọn câu tiếng Trung chuẩn ngữ pháp:",
                    "options": [
                        "我今天在学校学习汉语。",
                        "我学习汉语在学校今天。",
                        "我在今天学习汉语学校。",
                        "汉语学习我今天在学校。",
                    ],
                    "correct_answer": "我今天在学校学习汉语。",
                    "explanation_vi": "Trật tự chuẩn: Chủ ngữ + Thời gian + Địa điểm + Động từ + Tân ngữ.",
                }
            )
        else:
            drills.append(
                {
                    "skill_tag": tag,
                    "title_vi": f"Ôn tập chuyên sâu: {tag}",
                    "grammar_or_phonetic_rule_vi": "Chia động từ đúng thì và hòa hợp chủ ngữ - động từ.",
                    "practice_question": "Choose the grammatically accurate sentence:",
                    "options": [
                        "She goes to the office early every morning.",
                        "She go to the office early every morning.",
                        "She going to the office early every morning.",
                        "She is go to the office early every morning.",
                    ],
                    "correct_answer": "She goes to the office early every morning.",
                    "explanation_vi": "Chủ ngữ ngôi thứ 3 số ít 'She' đi với 'goes'.",
                }
            )

    return {
        "coach_message_vi": f"AI Tutor đã tạo {len(drills)} bài tập củng cố cho {', '.join(tags)}.",
        "drills": drills,
    }


def build_offline_gemini_payload(req_json: dict[str, Any]) -> dict[str, Any]:
    """Classify Gemini prompt and return a deterministic schema-valid JSON dict."""
    prompt = _extract_prompt_text(req_json)
    seq = next(_SEQ_COUNTER)

    if "Học viên vừa làm sai các skill_tags:" in prompt:
        return _build_remedial_payload(prompt)
    if "Learner's Current Spoken Transcript" in prompt:
        return _build_voice_turn_payload(prompt)
    if "Evaluate the student's actual essay thoroughly" in prompt:
        lang = "zh" if "HSK Mandarin" in prompt else "en"
        return _build_writing_eval_payload(lang)
    if "listening dialogue exercise" in prompt:
        lang = "zh" if "Chinese Mandarin" in prompt else "en"
        return _build_listening_payload(lang, seq)
    if "AI speaking practice scenario" in prompt:
        lang = "zh" if "Chinese Mandarin" in prompt else "en"
        mode_match = re.search(r"for mode '([^']+)'", prompt)
        mode = mode_match.group(1) if mode_match else ("hskk_speaking" if lang == "zh" else "daily_scenario")
        return _build_speaking_payload(lang, mode, seq)
    if "reading comprehension passage" in prompt:
        lang = "zh" if "Chinese Mandarin" in prompt else "en"
        return _build_reading_payload(lang, seq)
    if "writing prompt" in prompt:
        lang = "zh" if "Chinese Mandarin" in prompt else "en"
        return _build_writing_prompt_payload(lang, seq)

    return _build_writing_prompt_payload("en", seq)


class OfflineGeminiAsyncClient(_REAL_ASYNC_CLIENT):
    """Drop-in httpx.AsyncClient replacement that stubs only generativelanguage.googleapis.com."""

    async def post(self, url: Any, *args: Any, **kwargs: Any) -> httpx.Response:
        if "generativelanguage.googleapis.com" in str(url):
            req_json = kwargs.get("json") or {}
            payload = build_offline_gemini_payload(req_json)
            body = {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": json.dumps(payload, ensure_ascii=False)}],
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 110,
                    "candidatesTokenCount": 190,
                    "totalTokenCount": 300,
                },
            }
            return httpx.Response(
                status_code=200,
                json=body,
                request=httpx.Request("POST", str(url)),
            )
        return await super().post(url, *args, **kwargs)


@contextmanager
def install_offline_gemini_stub(*, ensure_api_key: bool = True) -> Iterator[None]:
    """Context manager enabling deterministic offline Gemini stub for E2E scripts."""
    prev_client = httpx.AsyncClient
    prev_key = settings.GEMINI_API_KEY
    httpx.AsyncClient = OfflineGeminiAsyncClient  # type: ignore[misc]
    if ensure_api_key and not settings.GEMINI_API_KEY.strip():
        settings.GEMINI_API_KEY = "offline-deterministic-test-key"
    try:
        yield
    finally:
        httpx.AsyncClient = prev_client  # type: ignore[misc]
        if ensure_api_key:
            settings.GEMINI_API_KEY = prev_key
