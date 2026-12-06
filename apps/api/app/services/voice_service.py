import asyncio
import contextlib
from datetime import datetime, timezone
import re
import time
from typing import Any
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.factory import AIProviderFactory
from app.ai.providers.voice_providers import dual_path_voice_engine
from app.services.assessment_service import _blend_skill_score
from app.models.progress import LearningMistake, SkillAssessment
from app.models.user import UserProfile
from app.models.vocabulary import UserVocabulary, Vocabulary
from app.models.voice import AIConversation, ConversationMessage
from app.schemas.voice import (
    ConversationMessageSchema,
    CueCardPrompt,
    GrammarCorrectionLayer,
    GrammarIssueItem,
    PostSessionDiagnosticReportSchema,
    ProcessVoiceTurnRequest,
    ProcessVoiceTurnResponse,
    PronunciationAssessmentLayer,
    SampleUtteranceOption,
    SaveVoiceVocabToFSRSRequest,
    SaveVoiceVocabToFSRSResponse,
    SemanticFeedbackLayer,
    StartVoiceSessionRequest,
    StructuredVoiceFeedback,
    SuggestedVocabCard,
    TranscriptionLayer,
    VoiceScenarioPreset,
    VoiceSessionDetailResponse,
    VoiceTurnTelemetry,
)

VOICE_SCENARIO_PRESETS: list[VoiceScenarioPreset] = [
    # ==========================================================================
    # CHINESE MANDARIN SCENARIOS (HSK 3.0 / 2.0 & HSKK)
    # ==========================================================================
    VoiceScenarioPreset(
        scenario_id="zh-hskk-elementary-exam",
        language_code="zh",
        mode="hskk_speaking",
        mode_label="6. Chinese Speaking & HSKK Simulator",
        title="HSKK Sơ cấp & HSK 3.0 Band 1–2: Lịch trình Học tập & Đời sống",
        subtitle_vi="Luyện phản xạ trả lời câu hỏi ngắn & trình bày chủ đề theo chuẩn thi HSKK Sơ-Trung cấp, chấm sát 4 thanh điệu và biến điệu.",
        target_level="HSK 3.0 Band 1–2 (HSKK Sơ cấp)",
        ai_persona="Giám khảo & Giáo viên HSKK Bắc Kinh (Chuẩn âm Phổ thông)",
        opening_line_target="你好！欢迎来到HSKK口语模拟室。请先用汉语介绍一下：你今天在哪儿学习汉语？",
        opening_line_phonetic="Nǐ hǎo! Huānyíng lái dào HSKK kǒuyǔ mónǐshì. Qǐng xiān yòng Hànyǔ jièshào yíxià: Nǐ jīntiān zài nǎr xuéxí Hànyǔ?",
        opening_line_vi="Xin chào! Chào mừng bạn đến phòng mô phỏng HSKK. Trước tiên hãy giới thiệu bằng tiếng Trung: Hôm nay bạn học tiếng Trung ở đâu?",
        cue_card=CueCardPrompt(
            topic_title="HSKK Part 3 Prompt: 介绍一下你每天学习汉语的习惯 (Giới thiệu thói quen học tiếng Trung mỗi ngày)",
            prep_time_seconds=60,
            speak_time_seconds=90,
            bullet_points=[
                "你每天几点开始学习汉语？(Mỗi ngày bạn bắt đầu học lúc mấy giờ?)",
                "你在哪儿学习？跟谁一起练习口语？(Bạn học ở đâu? Luyện khẩu ngữ cùng ai?)",
                "你觉得声调和汉字笔画难不难？(Bạn thấy thanh điệu và nét chữ Hán có khó không?)",
            ],
            exam_note_vi="Lưu ý: Chế độ HSKK dùng Browser SpeechRecognition → Gemini API để rèn phản xạ, sửa lỗi ngữ pháp & diễn đạt (chấm điểm phát âm âm học/thanh điệu hiện ở trạng thái UNSUPPORTED).",
        ),
        sample_utterances=[
            SampleUtteranceOption(
                label_vi="🎯 Nói chuẩn ngữ pháp SVO & Biến điệu (Đạt điểm cao)",
                spoken_text="老师好！我今天在学校学习汉语，我还买了两本汉语书。",
                phonetic_hint="Lǎoshī hǎo! Wǒ jīntiān zài xuéxiào xuéxí Hànyǔ, wǒ hái mǎi le liǎng běn Hànyǔ shū.",
                simulated_audio_note="Trạng ngữ thời gian/địa điểm đặt đúng trước động từ + dùng đúng lượng từ 本 (běn).",
            ),
            SampleUtteranceOption(
                label_vi="⚠️ Nói sai trật tự câu SVO (Kích hoạt Implicit Recasting & Lưu Sổ lỗi)",
                spoken_text="我学习汉语在学校今天。",
                phonetic_hint="Wǒ xuéxí Hànyǔ zài xuéxiào jīntiān.",
                simulated_audio_note="Lỗi đặt địa điểm '在学校' và thời gian '今天' ở cuối câu.",
            ),
            SampleUtteranceOption(
                label_vi="⚠️ Nói sai lượng từ sách (Dùng 个 thay vì 本)",
                spoken_text="我有两个汉语书，我正在准备考试。",
                phonetic_hint="Wǒ yǒu liǎng gè Hànyǔ shū, wǒ zhèngzài zhǔnbèi kǎoshì.",
                simulated_audio_note="Lỗi dùng lượng từ '个 (gè)' cho sách '书 (shū)'.",
            ),
        ],
    ),
    VoiceScenarioPreset(
        scenario_id="zh-roleplay-beijing-teahouse",
        language_code="zh",
        mode="roleplay",
        mode_label="3. Roleplay (Nhập vai Nhân vật)",
        title="Nhập vai: Gọi món & Trò chuyện với Chủ quán Trà Bắc Kinh",
        subtitle_vi="Luyện giao tiếp tự nhiên, phân biệt âm quặt lưỡi zh/ch/sh và biến điệu 一 (yī) / 不 (bù).",
        target_level="HSK 3.0 Band 1–2",
        ai_persona="Chủ quán trà lâu năm tại Bắc Kinh (Thân thiện, phát âm chuẩn)",
        opening_line_target="欢迎光临老北京茶馆！请问您今天想喝一杯什么茶？",
        opening_line_phonetic="Huānyíng guānglín Lǎo Běijīng cháguǎn! Qǐngwèn nín jīntiān xiǎng hē yì bēi shénme chá?",
        opening_line_vi="Chào mừng quý khách đến quán trà Bắc Kinh xưa! Xin hỏi hôm nay bạn muốn uống một tách trà gì?",
        sample_utterances=[
            SampleUtteranceOption(
                label_vi="🎯 Gọi trà chuẩn biến điệu (yì bēi / hén hǎo)",
                spoken_text="你好！我想喝一杯乌龙茶，这里的茶很好喝。",
                phonetic_hint="Ní hǎo! Wǒ xiǎng hē yì bēi wūlóngchá, zhèlǐ de chá hén hǎo hē.",
                simulated_audio_note="Áp dụng chuẩn biến điệu 3+3 và yī + thanh 1 -> yì bēi.",
            ),
        ],
    ),
    VoiceScenarioPreset(
        scenario_id="zh-free-talk-friend",
        language_code="zh",
        mode="free_talk",
        mode_label="1. Free Conversation (Trò chuyện tự do)",
        title="Free Talk: Trò chuyện tự do cuối tuần cùng Người bạn Trung Quốc",
        subtitle_vi="Không giới hạn kịch bản; AI chủ động gợi mở và kiểm tra lại các lỗi trong Sổ cái lỗi sai.",
        target_level="HSK 3.0 Band 1–3",
        ai_persona="Lin Wei – Bạn đồng hành bản xứ tại Thượng Hải",
        opening_line_target="嗨！周末过得怎么样？你昨天去哪儿玩了？",
        opening_line_phonetic="Hāi! Zhōumò guò de zěnmeyàng? Nǐ zuótiān qù nǎr wán le?",
        opening_line_vi="Chào bạn! Cuối tuần thế nào? Hôm qua bạn đã đi đâu chơi?",
        sample_utterances=[
            SampleUtteranceOption(
                label_vi="🎯 Chia sẻ hoạt động cuối tuần chuẩn ngữ pháp",
                spoken_text="我昨天在家里看了一本中国历史书，还练习了汉字。",
                phonetic_hint="Wǒ zuótiān zài jiālǐ kàn le yì běn Zhōngguó lìshǐ shū, hái liànxí le Hànzì.",
                simulated_audio_note="Chuẩn cấu trúc hoàn thành với trợ từ 了 (le).",
            ),
        ],
    ),
    # ==========================================================================
    # ENGLISH SCENARIOS (CEFR, IELTS SPEAKING, TOEIC SPEAKING, ROLEPLAY)
    # ==========================================================================
    VoiceScenarioPreset(
        scenario_id="en-ielts-speaking-simulator",
        language_code="en",
        mode="ielts_speaking",
        mode_label="4. IELTS Speaking Simulator (Part 1, 2 & 3)",
        title="IELTS Speaking Full Simulator: Work, Daily Routine & Cue Card",
        subtitle_vi="Luyện chuẩn Part 1, Part 2 (1 phút chuẩn bị + Cue Card) & Part 3. Chấm điểm tham khảo theo 4 tiêu chí IELTS.",
        target_level="CEFR B1–C1 (IELTS Band 6.5–7.5 Target)",
        ai_persona="Certified IELTS Speaking Examiner Persona (British/American Neutral)",
        opening_line_target="Good morning! Welcome to the LinguaAI IELTS Speaking Simulator. Let's begin with Part 1: Could you tell me about your typical daily routine and how you commute to work?",
        opening_line_phonetic="/ɡʊd ˈmɔːr.nɪŋ | ˈwel.kəm tuː ðə ˈlɪŋ.ɡwə eɪ.aɪ ˈaɪ.elts ˈspiː.kɪŋ ˈsɪm.jə.leɪ.t̬ər | kʊd juː tel miː əˈbaʊt jʊr ˈtɪp.ɪ.kəl ˈdeɪ.li ruːˈtiːn/",
        opening_line_vi="Chào buổi sáng! Chào mừng bạn đến với Phòng mô phỏng IELTS Speaking. Hãy bắt đầu với Part 1: Bạn có thể chia sẻ về lịch trình hàng ngày và cách bạn đi làm không?",
        cue_card=CueCardPrompt(
            topic_title="IELTS Part 2 Cue Card: Describe a skill or foreign language you recently started learning",
            prep_time_seconds=60,
            speak_time_seconds=120,
            bullet_points=[
                "What the skill or language is and why you chose it",
                "How you practice it in your daily routine",
                "What difficulties you encountered in the past",
                "And explain how mastering this skill will benefit your future career",
            ],
            exam_note_vi="Lưu ý: Điểm Band Score được chấm tham khảo bởi AI theo 4 tiêu chí chuẩn (Fluency & Coherence, Lexical Resource, Grammatical Range & Accuracy, Pronunciation).",
        ),
        sample_utterances=[
            SampleUtteranceOption(
                label_vi="🎯 Phản hồi chuẩn C1 Collocations & Nối âm (Đạt Band 7.5+)",
                spoken_text="I usually stick to a structured morning routine and commute to work by metro. Yesterday, I had a productive strategy meeting with our international team.",
                phonetic_hint="/aɪ ˈjuː.ʒu.ə.li stɪk tuː ə ˈstrʌk.tʃərd ˈmɔːr.nɪŋ ruːˈtiːn ænd kəˈmjuːt tuː wɜːrk baɪ ˈmet.roʊ/",
                simulated_audio_note="Sử dụng đúng collocation 'stick to a routine', 'commute to work' và chia quá khứ đơn 'had' chính xác.",
            ),
            SampleUtteranceOption(
                label_vi="⚠️ Mắc lỗi Quá khứ đơn 'Yesterday I go...' (Kích hoạt Implicit Recasting)",
                spoken_text="Yesterday I go to the office early and meet my manager to discuss the project.",
                phonetic_hint="/ˈjes.tər.deɪ aɪ ɡoʊ tuː ðə ˈɑː.fɪs ˈɜːr.li ænd miːt maɪ ˈmæn.ɪ.dʒər/",
                simulated_audio_note="Lỗi quên chia động từ bất quy tắc ở quá khứ đơn ('go' -> 'went', 'meet' -> 'met').",
            ),
            SampleUtteranceOption(
                label_vi="⚠️ Mắc lỗi Hòa hợp Chủ ngữ - Động từ 'Everyone speak...'",
                spoken_text="Everyone in my department speak English every day during our stand-up.",
                phonetic_hint="/ˈev.ri.wʌn ɪn maɪ dɪˈpɑːrt.mənt spiːk ˈɪŋ.ɡlɪʃ ˈev.ri deɪ/",
                simulated_audio_note="Lỗi thiếu âm đuôi /-s/ sau động từ đi với chủ ngữ 'Everyone'.",
            ),
        ],
    ),
    VoiceScenarioPreset(
        scenario_id="en-toeic-speaking-simulator",
        language_code="en",
        mode="toeic_speaking",
        mode_label="5. TOEIC Speaking Simulator",
        title="TOEIC Speaking: Workplace Problem Solving & Expressing an Opinion",
        subtitle_vi="Luyện phản xạ trả lời câu hỏi công sở và đề xuất giải pháp theo chuẩn cấu trúc TOEIC Speaking.",
        target_level="TOEIC Speaking 160–200",
        ai_persona="Corporate Communications Coach",
        opening_line_target="Hello! In this TOEIC Speaking task, imagine a client has requested an urgent itinerary change for tomorrow's conference. How would you respond and resolve this issue?",
        opening_line_phonetic="/həˈloʊ | ɪn ðɪs ˈtoʊ.ɪk ˈspiː.kɪŋ tæsk | haʊ wʊd juː rɪˈspɑːnd ænd rɪˈzɑːlv ðɪs ˈɪʃ.uː/",
        opening_line_vi="Xin chào! Trong bài TOEIC Speaking này, giả sử khách hàng yêu cầu thay đổi gấp lịch trình hội nghị ngày mai. Bạn sẽ phản hồi và giải quyết thế nào?",
        sample_utterances=[
            SampleUtteranceOption(
                label_vi="🎯 Đề xuất giải pháp chuyên nghiệp chuẩn TOEIC",
                spoken_text="First, I would immediately review the updated itinerary and schedule a quick call with the venue coordinator.",
                phonetic_hint="/fɜːrst aɪ wʊd ɪˈmiː.di.ət.li rɪˈvjuː ði ʌpˈdeɪ.t̬ɪd aɪˈtɪn.ə.rer.i/",
                simulated_audio_note="Sử dụng cấu trúc đề xuất lịch sự 'I would immediately...' và từ vựng TOEIC 'itinerary'.",
            ),
        ],
    ),
    VoiceScenarioPreset(
        scenario_id="en-daily-job-interview",
        language_code="en",
        mode="daily_scenario",
        mode_label="2. Daily Conversation (Tình huống Thực tế)",
        title="Daily Scenario: Job Interview & Introducing Professional Strengths",
        subtitle_vi="Tình huống phỏng vấn xin việc và giới thiệu bản thân tại công ty đa quốc gia.",
        target_level="CEFR A2–B2",
        ai_persona="Sarah – Senior Tech Recruiter",
        opening_line_target="Hi there! Thanks for joining today's interview. Could you start by introducing yourself and telling me about a recent project you worked on?",
        opening_line_phonetic="/haɪ ðer | θæŋks fɔːr ˈdʒɔɪ.nɪŋ təˈdeɪz ˈɪn.t̬ər.vjuː/",
        opening_line_vi="Xin chào! Cảm ơn bạn đã tham gia buổi phỏng vấn hôm nay. Bạn có thể giới thiệu bản thân và kể về một dự án gần đây bạn đã thực hiện không?",
        sample_utterances=[
            SampleUtteranceOption(
                label_vi="🎯 Giới thiệu dự án mạch lạc",
                spoken_text="Certainly! Last month, I collaborated with our engineering team to launch a real-time analytics dashboard.",
                phonetic_hint="/ˈsɜːr.tən.li | læst mʌnθ aɪ kəˈlæb.ə.reɪ.t̬ɪd wɪð ˈaʊ.ər ˌen.dʒɪˈnɪr.ɪŋ tiːm/",
                simulated_audio_note="Chia đúng thì quá khứ đơn 'collaborated' với phát âm đuôi /-ɪd/ chuẩn.",
            ),
        ],
    ),
]


async def list_voice_scenarios(
    language_code: str | None = None,
    db: AsyncSession | None = None,
    user_id: uuid.UUID | None = None,
) -> list[VoiceScenarioPreset]:
    generated: list[VoiceScenarioPreset] = []
    if db is not None and user_id is not None:
        from app.services.exercise_generator_service import list_persisted_exercises

        langs = [language_code] if language_code in {"en", "zh"} else ["en", "zh"]
        for lang in langs:
            for row in await list_persisted_exercises(db, user_id, "speaking", lang):
                try:
                    generated.append(VoiceScenarioPreset.model_validate(row.payload_json))
                except Exception:
                    continue

    static = (
        [s for s in VOICE_SCENARIO_PRESETS if s.language_code == language_code]
        if language_code
        else VOICE_SCENARIO_PRESETS
    )
    return [*generated, *static]


def _find_preset(language_code: str, mode: str, scenario_id: str | None) -> VoiceScenarioPreset:
    if scenario_id:
        for p in VOICE_SCENARIO_PRESETS:
            if p.scenario_id == scenario_id:
                return p
    for p in VOICE_SCENARIO_PRESETS:
        if p.language_code == language_code and p.mode == mode:
            return p
    for p in VOICE_SCENARIO_PRESETS:
        if p.language_code == language_code:
            return p
    return VOICE_SCENARIO_PRESETS[0]


async def _resolve_preset(
    db: AsyncSession,
    user_id: uuid.UUID,
    language_code: str,
    mode: str,
    scenario_id: str | None,
) -> VoiceScenarioPreset:
    if scenario_id:
        for p in VOICE_SCENARIO_PRESETS:
            if p.scenario_id == scenario_id:
                return p
        from app.services.exercise_generator_service import get_persisted_exercise_by_id

        persisted = await get_persisted_exercise_by_id(db, user_id, "speaking", scenario_id)
        if persisted:
            return VoiceScenarioPreset.model_validate(persisted.payload_json)
    return _find_preset(language_code, mode, None)


async def start_voice_session(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: StartVoiceSessionRequest,
) -> VoiceSessionDetailResponse:
    """Create a new AI Voice Tutor session with Active Mistake Memory Injection."""
    preset = await _resolve_preset(db, user_id, payload.language_code, payload.mode, payload.scenario_id)

    # 1. Active Memory Injection: Fetch top high-priority unresolved mistakes from learning_mistakes
    mistakes_rows = (
        await db.execute(
            select(LearningMistake)
            .where(
                LearningMistake.user_id == user_id,
                LearningMistake.language_code == payload.language_code,
                LearningMistake.mastery_score < 0.8,
            )
            .order_by(LearningMistake.frequency.desc(), LearningMistake.last_occurred_at.desc())
            .limit(5)
        )
    ).scalars().all()

    injected_tags = [m.category_tag for m in mistakes_rows]
    mistakes_dicts = [
        {
            "mistake_type": m.mistake_type,
            "category_tag": m.category_tag,
            "incorrect_input": m.incorrect_input,
            "correct_suggestion": m.correct_suggestion,
            "frequency": m.frequency,
        }
        for m in mistakes_rows
    ]

    llm = AIProviderFactory.get_llm_provider()
    active_memory_prompt = await llm.build_active_memory_system_prompt(
        language_code=payload.language_code,
        mode=preset.mode,
        target_level=payload.target_level or preset.target_level,
        high_priority_mistakes=mistakes_dicts,
    )

    conv = AIConversation(
        user_id=user_id,
        language_code=payload.language_code,
        mode=preset.mode,
        scenario_title=payload.custom_topic or preset.title,
        target_level=payload.target_level or preset.target_level,
        speech_speed=payload.speech_speed,
        injected_mistake_ids=injected_tags,
        duration_seconds=0,
        status="active",
        post_session_report_json={
            "active_memory_prompt": active_memory_prompt,
            "scenario_id": preset.scenario_id,
            "target_vocabulary": preset.target_vocabulary,
        },
    )
    db.add(conv)
    await db.flush()

    opening_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        transcript_text=preset.opening_line_target,
        phonetic_annotation=preset.opening_line_phonetic,
        translation_vi=preset.opening_line_vi,
        audio_duration_ms=3800,
        pronunciation_assessment_json={},
        grammar_feedback_json={},
    )
    db.add(opening_msg)
    await db.commit()
    await db.refresh(conv)
    await db.refresh(opening_msg)

    return VoiceSessionDetailResponse(
        conversation_id=conv.id,
        language_code=payload.language_code,
        mode=preset.mode,
        scenario_title=conv.scenario_title,
        target_level=conv.target_level,
        speech_speed=conv.speech_speed,
        status=conv.status,
        duration_seconds=conv.duration_seconds,
        injected_mistake_ids=injected_tags,
        active_memory_prompt=active_memory_prompt,
        cue_card=preset.cue_card,
        sample_utterances=preset.sample_utterances,
        messages=[
            ConversationMessageSchema(
                id=opening_msg.id,
                role="assistant",
                transcript_text=opening_msg.transcript_text,
                phonetic_annotation=opening_msg.phonetic_annotation,
                translation_vi=opening_msg.translation_vi,
                audio_duration_ms=opening_msg.audio_duration_ms,
                pronunciation_assessment={},
                grammar_feedback={},
                created_at=opening_msg.created_at,
            )
        ],
        post_session_report=conv.post_session_report_json or {},
    )


async def get_voice_session_detail(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> VoiceSessionDetailResponse:
    conv = (
        await db.execute(
            select(AIConversation)
            .options(selectinload(AIConversation.messages))
            .where(
                AIConversation.id == conversation_id,
                AIConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy phiên hội thoại AI Voice Tutor.",
        )

    rep_meta = conv.post_session_report_json or {}
    preset = _find_preset(conv.language_code, conv.mode, rep_meta.get("scenario_id"))

    return VoiceSessionDetailResponse(
        conversation_id=conv.id,
        language_code=conv.language_code,  # type: ignore[arg-type]
        mode=conv.mode,  # type: ignore[arg-type]
        scenario_title=conv.scenario_title,
        target_level=conv.target_level,
        speech_speed=conv.speech_speed,
        status=conv.status,
        duration_seconds=conv.duration_seconds,
        injected_mistake_ids=conv.injected_mistake_ids or [],
        active_memory_prompt=str(rep_meta.get("active_memory_prompt", "")),
        cue_card=preset.cue_card,
        sample_utterances=preset.sample_utterances,
        messages=[
            ConversationMessageSchema(
                id=m.id,
                role=m.role,  # type: ignore[arg-type]
                transcript_text=m.transcript_text,
                phonetic_annotation=m.phonetic_annotation,
                translation_vi=m.translation_vi,
                audio_duration_ms=m.audio_duration_ms,
                pronunciation_assessment=m.pronunciation_assessment_json or {},
                grammar_feedback=m.grammar_feedback_json or {},
                created_at=m.created_at,
            )
            for m in sorted(conv.messages, key=lambda x: x.created_at)
        ],
        post_session_report=rep_meta,
    )


def _compute_voice_turn_skill_score(
    language_code: str,
    spoken_text: str,
    has_mistake: bool,
    issue_count: int,
) -> float:
    """Compute a grounded, non-inflating turn score from text/grammar evidence (acoustic scoring UNSUPPORTED)."""
    cleaned = spoken_text.strip()
    if language_code == "zh":
        hanzi_count = sum(1 for ch in cleaned if "\u4e00" <= ch <= "\u9fff")
        length_units = hanzi_count if hanzi_count > 0 else len(cleaned.replace(" ", ""))
        is_trivial = length_units < 4
    else:
        words = [w for w in cleaned.split() if w.strip()]
        length_units = len(words)
        is_trivial = length_units < 3

    if has_mistake:
        base_score = max(20.0, 55.0 - 10.0 * max(0, issue_count - 1))
        return round(min(35.0, base_score) if is_trivial else base_score, 1)

    if is_trivial:
        return round(min(35.0, 20.0 + length_units * 5.0), 1)

    return round(min(88.0, 62.0 + min(26.0, length_units * 2.5)), 1)


async def process_voice_turn(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    payload: ProcessVoiceTurnRequest,
    cancel_event: asyncio.Event | None = None,
) -> ProcessVoiceTurnResponse:
    """Execute Dual-Path Processing for a spoken turn: Path A (Gemini Reply + 4-Layer Feedback) + Path B (Text Heuristic & Mistake Ledger)."""
    turn_start = time.perf_counter()

    conv = (
        await db.execute(
            select(AIConversation).where(
                AIConversation.id == conversation_id,
                AIConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy phiên hội thoại.",
        )

    conv_id = conv.id
    conv_lang = conv.language_code
    conv_mode = conv.mode
    conv_title = conv.scenario_title
    conv_level = conv.target_level

    # Path B: Deterministic Text-Heuristic & Grammar Diagnostic
    pron_diag, gram_diag = await dual_path_voice_engine.analyze_turn_dual_path(
        language_code=conv_lang,
        user_text=payload.spoken_text,
        audio_duration_ms=payload.audio_duration_ms,
    )

    # Active Memory Injection: query user's real top 3 unresolved LearningMistake records
    unresolved_mistakes = (
        await db.execute(
            select(LearningMistake)
            .where(
                LearningMistake.user_id == user_id,
                LearningMistake.language_code == conv_lang,
                LearningMistake.mastery_score < 0.8,
            )
            .order_by(LearningMistake.frequency.desc(), LearningMistake.last_occurred_at.desc())
            .limit(3)
        )
    ).scalars().all()
    injected_mistakes = [
        {
            "mistake_type": m.mistake_type,
            "category_tag": m.category_tag,
            "incorrect_input": m.incorrect_input,
            "correct_suggestion": m.correct_suggestion,
            "frequency": m.frequency,
            "mastery_score": m.mastery_score,
        }
        for m in unresolved_mistakes
    ]

    # Recent conversation history for coherent multi-turn Gemini dialogue
    recent_rows = (
        await db.execute(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conv_id)
            .order_by(ConversationMessage.created_at.desc())
            .limit(6)
        )
    ).scalars().all()
    conversation_history = [
        {"role": m.role, "text": m.transcript_text}
        for m in reversed(recent_rows)
    ]

    # Release DB connection before external Gemini HTTP call so barge-in cancellation
    # only cancels the HTTP request and never invalidates a DB pool connection.
    await db.rollback()
    if cancel_event is not None and cancel_event.is_set():
        raise asyncio.CancelledError()

    # Path A: Synchronous Gemini Tutor Reply + Grammar Correction + Semantic Feedback + Telemetry
    llm_coro = dual_path_voice_engine.generate_synchronous_tutor_reply(
        language_code=conv_lang,
        mode=conv_mode,
        scenario_title=conv_title,
        target_level=conv_level,
        user_text=payload.spoken_text,
        injected_mistakes=injected_mistakes,
        grammar_diag=gram_diag,
        user_id=user_id,
        conversation_history=conversation_history,
    )
    if cancel_event is not None:
        llm_task = asyncio.create_task(llm_coro)
        cancel_wait = asyncio.create_task(cancel_event.wait())
        done, pending = await asyncio.wait(
            {llm_task, cancel_wait},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for p in pending:
            p.cancel()
        if cancel_wait in done and not llm_task.done():
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await llm_task
            raise asyncio.CancelledError()
        tutor_reply = await llm_task
        if cancel_event.is_set():
            raise asyncio.CancelledError()
    else:
        tutor_reply = await llm_coro

    gc_raw = tutor_reply.get("grammar_correction") or {}
    issues_objs = [
        GrammarIssueItem(
            original=str(it.get("original", "")),
            corrected=str(it.get("corrected", "")),
            category_tag=it.get("category_tag"),
            rule_vi=str(it.get("rule_vi", "")),
        )
        for it in (gc_raw.get("issues") or [])
        if isinstance(it, dict)
    ]
    grammar_correction_layer = GrammarCorrectionLayer(
        has_errors=bool(gc_raw.get("has_errors", False)),
        corrected_text=str(gc_raw.get("corrected_text") or payload.spoken_text),
        issues=issues_objs,
        explanation_vi=str(gc_raw.get("explanation_vi") or ""),
    )

    sf_raw = tutor_reply.get("semantic_feedback") or {}
    semantic_feedback_layer = SemanticFeedbackLayer(
        relevance_note=str(sf_raw.get("relevance_note") or ""),
        natural_alternatives=[
            str(a) for a in (sf_raw.get("natural_alternatives") or []) if str(a).strip()
        ],
        coaching_tip_vi=str(sf_raw.get("coaching_tip_vi") or ""),
    )

    # Enrich Path B grammar_diag if Gemini detected an error when Path B rule-check missed it
    if not gram_diag.has_mistake and grammar_correction_layer.has_errors:
        first_tag = next((it.category_tag for it in issues_objs if it.category_tag), None)
        gram_diag.has_mistake = True
        gram_diag.mistake_type = gram_diag.mistake_type or "grammar"
        gram_diag.category_tag = first_tag or "gemini_grammar_check"
        gram_diag.recast_or_corrected_text = grammar_correction_layer.corrected_text
        gram_diag.explanation_vi = grammar_correction_layer.explanation_vi or gram_diag.explanation_vi
    if semantic_feedback_layer.natural_alternatives:
        gram_diag.upgraded_native_expression = semantic_feedback_layer.natural_alternatives[0]

    structured_feedback = StructuredVoiceFeedback(
        transcription=TranscriptionLayer(
            text=payload.spoken_text,
            language_code=conv_lang,  # type: ignore[arg-type]
            audio_duration_ms=payload.audio_duration_ms,
            source="browser_web_speech_api",
        ),
        grammar_correction=grammar_correction_layer,
        semantic_feedback=semantic_feedback_layer,
        pronunciation_assessment=PronunciationAssessmentLayer(),
    )

    telemetry_raw = tutor_reply.get("telemetry") or {}
    total_server_ms = round((time.perf_counter() - turn_start) * 1000.0, 2)
    turn_telemetry = VoiceTurnTelemetry(
        llm_latency_ms=float(telemetry_raw.get("llm_latency_ms") or 0.0),
        total_server_ms=total_server_ms,
        prompt_tokens=int(telemetry_raw.get("prompt_tokens") or 0),
        completion_tokens=int(telemetry_raw.get("completion_tokens") or 0),
        total_tokens=int(telemetry_raw.get("total_tokens") or 0),
        provider=str(telemetry_raw.get("provider") or "gemini"),
        model=str(telemetry_raw.get("model") or ""),
    )

    conv = await db.get(AIConversation, conv_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy phiên hội thoại.",
        )

    user_msg = ConversationMessage(
        conversation_id=conv_id,
        role="user",
        transcript_text=payload.spoken_text,
        phonetic_annotation=pron_diag.tokens[0].observed_phonetic if pron_diag.tokens else "",
        translation_vi=None,
        audio_duration_ms=payload.audio_duration_ms,
        pronunciation_assessment_json=pron_diag.model_dump(mode="json"),
        grammar_feedback_json=gram_diag.model_dump(mode="json"),
    )
    assistant_msg = ConversationMessage(
        conversation_id=conv_id,
        role="assistant",
        transcript_text=tutor_reply["ai_reply_text"],
        phonetic_annotation=tutor_reply.get("ai_reply_pinyin_or_ipa", ""),
        translation_vi=tutor_reply.get("ai_reply_translation_vi"),
        audio_duration_ms=3600,
        pronunciation_assessment_json=structured_feedback.pronunciation_assessment.model_dump(mode="json"),
        grammar_feedback_json={
            "structured_feedback": structured_feedback.model_dump(mode="json"),
            "turn_telemetry": turn_telemetry.model_dump(mode="json"),
        },
    )
    db.add_all([user_msg, assistant_msg])

    conv.duration_seconds += max(4, int(payload.audio_duration_ms / 1000) + 3)

    # Record or update mistake in Structured Mistake Ledger (learning_mistakes)
    recorded_tag: str | None = None
    if gram_diag.has_mistake and gram_diag.category_tag:
        recorded_tag = gram_diag.category_tag
        existing = (
            await db.execute(
                select(LearningMistake).where(
                    LearningMistake.user_id == user_id,
                    LearningMistake.language_code == conv_lang,
                    LearningMistake.category_tag == gram_diag.category_tag,
                )
            )
        ).scalars().first()

        if existing:
            existing.frequency += 1
            existing.incorrect_input = gram_diag.original_text
            existing.correct_suggestion = gram_diag.recast_or_corrected_text
            existing.explanation_vi = gram_diag.explanation_vi
            existing.context_source = "speaking_studio"
            existing.mastery_score = max(0.1, round(existing.mastery_score - 0.1, 2))
            existing.priority = "high"
            existing.last_occurred_at = datetime.now(timezone.utc)
        else:
            db.add(
                LearningMistake(
                    user_id=user_id,
                    language_code=conv_lang,
                    mistake_type=gram_diag.mistake_type or "grammar",
                    category_tag=gram_diag.category_tag,
                    incorrect_input=gram_diag.original_text,
                    correct_suggestion=gram_diag.recast_or_corrected_text,
                    explanation_vi=gram_diag.explanation_vi,
                    context_source="speaking_studio",
                    frequency=1,
                    mastery_score=0.25,
                    priority="high",
                    last_occurred_at=datetime.now(timezone.utc),
                )
            )

    # Update user XP & Speaking Skill Radar score
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile:
        profile.total_xp += 15
        profile.today_studied_minutes = min(240, profile.today_studied_minutes + 2)

    skill_row = (
        await db.execute(
            select(SkillAssessment).where(
                SkillAssessment.user_id == user_id,
                SkillAssessment.language_code == conv_lang,
            )
        )
    ).scalar_one_or_none()
    if skill_row:
        actual_turn_score = _compute_voice_turn_skill_score(
            language_code=conv_lang,
            spoken_text=payload.spoken_text,
            has_mistake=bool(gram_diag.has_mistake or grammar_correction_layer.has_errors),
            issue_count=len(grammar_correction_layer.issues),
        )
        skill_row.speaking_score = _blend_skill_score(skill_row.speaking_score, actual_turn_score)

    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(assistant_msg)

    return ProcessVoiceTurnResponse(
        conversation_id=conv.id,
        user_message=ConversationMessageSchema(
            id=user_msg.id,
            role="user",
            transcript_text=user_msg.transcript_text,
            phonetic_annotation=user_msg.phonetic_annotation,
            translation_vi=user_msg.translation_vi,
            audio_duration_ms=user_msg.audio_duration_ms,
            pronunciation_assessment=user_msg.pronunciation_assessment_json or {},
            grammar_feedback=user_msg.grammar_feedback_json or {},
            created_at=user_msg.created_at,
        ),
        assistant_message=ConversationMessageSchema(
            id=assistant_msg.id,
            role="assistant",
            transcript_text=assistant_msg.transcript_text,
            phonetic_annotation=assistant_msg.phonetic_annotation,
            translation_vi=assistant_msg.translation_vi,
            audio_duration_ms=assistant_msg.audio_duration_ms,
            pronunciation_assessment=assistant_msg.pronunciation_assessment_json or {},
            grammar_feedback=assistant_msg.grammar_feedback_json or {},
            created_at=assistant_msg.created_at,
        ),
        pronunciation_diagnostic=pron_diag,
        grammar_diagnostic=gram_diag,
        recorded_mistake_tag=recorded_tag,
        structured_feedback=structured_feedback,
        turn_telemetry=turn_telemetry,
    )


_EN_STOPWORDS = {
    "about", "after", "again", "always", "because", "before", "could", "during",
    "every", "everyone", "first", "found", "great", "hello", "might", "other",
    "please", "really", "should", "since", "something", "still", "thank", "thanks",
    "their", "there", "these", "thing", "think", "those", "today", "tomorrow",
    "usually", "where", "which", "while", "would", "yesterday", "yours",
}


async def _extract_session_vocabulary(
    db: AsyncSession,
    user_id: uuid.UUID,
    conv: AIConversation,
    user_msgs: list[ConversationMessage],
    assistant_msgs: list[ConversationMessage],
    grammar_corrections: list[dict[str, Any]],
    semantic_alternatives: list[str],
) -> list[SuggestedVocabCard]:
    """Extract real suggested vocabulary from scenario target_vocabulary and actual conversation terms."""
    if not user_msgs:
        return []

    cards: list[SuggestedVocabCard] = []
    seen_terms: set[str] = set()
    level_tag = conv.target_level[:20] if conv.target_level else ("HSK3" if conv.language_code == "zh" else "B1")
    rep_meta = conv.post_session_report_json or {}

    def _add_card(card: SuggestedVocabCard) -> None:
        key = card.term.strip().lower()
        if not key or key in seen_terms:
            return
        seen_terms.add(key)
        cards.append(card)

    # 1. Draw from scenario's target_vocabulary (persisted in session meta or preset)
    target_vocab = rep_meta.get("target_vocabulary")
    if not target_vocab:
        preset = await _resolve_preset(
            db, user_id, conv.language_code, conv.mode, rep_meta.get("scenario_id")
        )
        target_vocab = preset.target_vocabulary

    if isinstance(target_vocab, list):
        for raw in target_vocab:
            if not isinstance(raw, dict):
                continue
            term = str(raw.get("term") or "").strip()
            if not term:
                continue
            _add_card(
                SuggestedVocabCard(
                    term=term,
                    phonetic=str(raw.get("phonetic") or ""),
                    sino_vietnamese=raw.get("sino_vietnamese"),
                    part_of_speech=str(raw.get("part_of_speech") or "phrase"),
                    meaning_vi=str(raw.get("meaning_vi") or f"Từ vựng mục tiêu trong chủ đề {conv.scenario_title}"),
                    meaning_en=str(raw.get("meaning_en") or term),
                    example_target=str(raw.get("example_target") or (assistant_msgs[-1].transcript_text if assistant_msgs else term)),
                    example_vi=str(raw.get("example_vi") or (assistant_msgs[-1].translation_vi if assistant_msgs and assistant_msgs[-1].translation_vi else str(raw.get("meaning_vi") or term))),
                    level_tag=str(raw.get("level_tag") or level_tag),
                )
            )

    # 2. Match existing Vocabulary records from DB that actually appeared in the conversation
    conversation_sentences: list[tuple[str, str]] = []
    for m in user_msgs:
        conversation_sentences.append((m.transcript_text, "Câu nói của học viên trong phiên luyện nói."))
    for m in assistant_msgs:
        conversation_sentences.append((m.transcript_text, m.translation_vi or "Phản hồi từ AI Voice Tutor."))
    for gc in grammar_corrections:
        if gc.get("recast_or_corrected_text"):
            conversation_sentences.append((str(gc["recast_or_corrected_text"]), str(gc.get("explanation_vi") or "")))
        if gc.get("upgraded_native_expression"):
            conversation_sentences.append((str(gc["upgraded_native_expression"]), str(gc.get("explanation_vi") or "")))
    for alt in semantic_alternatives:
        conversation_sentences.append((alt, "Cách diễn đạt tự nhiên gợi ý cho lượt nói của bạn."))

    corpus_text = "\n".join(sent for sent, _ in conversation_sentences)
    vocab_rows = (
        await db.execute(
            select(Vocabulary).where(Vocabulary.language_code == conv.language_code).limit(150)
        )
    ).scalars().all()
    for v in vocab_rows:
        if len(cards) >= 6:
            break
        term = (v.term or "").strip()
        if not term:
            continue
        matched = (
            term in corpus_text
            if conv.language_code == "zh"
            else bool(re.search(rf"\b{re.escape(term)}\b", corpus_text, re.IGNORECASE))
        )
        if matched:
            _add_card(
                SuggestedVocabCard(
                    term=term,
                    phonetic=v.phonetic or "",
                    sino_vietnamese=v.sino_vietnamese,
                    part_of_speech=v.part_of_speech or "word",
                    meaning_vi=v.meaning_vi or term,
                    meaning_en=v.meaning_en or term,
                    example_target=v.example_target or corpus_text[:120],
                    example_vi=v.example_vi or v.meaning_vi or term,
                    level_tag=v.level_tag or level_tag,
                )
            )

    # 3. Extract notable conversation terms directly from semantic_alternatives, corrections, and transcripts
    if len(cards) < 4:
        for sent, vi_hint in reversed(conversation_sentences):
            if len(cards) >= 4:
                break
            if conv.language_code == "zh":
                # Extract 2-to-4-char Hanzi sequences from actual conversation sentences
                for seg in re.findall(r"[\u4e00-\u9fff]{2,4}", sent):
                    if len(cards) >= 4:
                        break
                    _add_card(
                        SuggestedVocabCard(
                            term=seg,
                            phonetic="",
                            part_of_speech="phrase",
                            meaning_vi=f"Cụm từ xuất hiện trong hội thoại: “{seg}”",
                            meaning_en=seg,
                            example_target=sent,
                            example_vi=vi_hint or sent,
                            level_tag=level_tag,
                        )
                    )
            else:
                for word in re.findall(r"[A-Za-z][A-Za-z'-]{4,}", sent):
                    if len(cards) >= 4:
                        break
                    if word.lower() in _EN_STOPWORDS:
                        continue
                    _add_card(
                        SuggestedVocabCard(
                            term=word.lower(),
                            phonetic="",
                            part_of_speech="vocabulary",
                            meaning_vi=f"Từ vựng dùng trong hội thoại: “{word.lower()}”",
                            meaning_en=word.lower(),
                            example_target=sent,
                            example_vi=vi_hint or sent,
                            level_tag=level_tag,
                        )
                    )

    return cards[:6]


async def complete_session_and_build_report(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
) -> PostSessionDiagnosticReportSchema:
    """Finalize voice session and synthesize comprehensive Post-Session Diagnostic Report."""
    conv = (
        await db.execute(
            select(AIConversation)
            .options(selectinload(AIConversation.messages))
            .where(
                AIConversation.id == conversation_id,
                AIConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy phiên hội thoại.",
        )

    ordered_msgs = sorted(conv.messages, key=lambda x: x.created_at)
    user_msgs = [m for m in ordered_msgs if m.role == "user"]
    assistant_msgs = [m for m in ordered_msgs if m.role == "assistant"]
    total_turns = len(user_msgs)

    pron_scores: list[float] = []
    wpm_values: list[int] = []
    grammar_corrections: list[dict[str, Any]] = []
    pron_breakdowns: list[dict[str, Any]] = []

    for m in user_msgs:
        p_json = m.pronunciation_assessment_json or {}
        g_json = m.grammar_feedback_json or {}
        if p_json.get("overall_score"):
            pron_scores.append(float(p_json["overall_score"]))
        if g_json.get("fluency_wpm"):
            wpm_values.append(int(g_json["fluency_wpm"]))

        if g_json:
            grammar_corrections.append(
                {
                    "original_text": g_json.get("original_text", m.transcript_text),
                    "recast_or_corrected_text": g_json.get(
                        "recast_or_corrected_text", m.transcript_text
                    ),
                    "upgraded_native_expression": g_json.get("upgraded_native_expression", ""),
                    "explanation_vi": g_json.get("explanation_vi", ""),
                    "has_mistake": bool(g_json.get("has_mistake", False)),
                    "category_tag": g_json.get("category_tag"),
                }
            )
        for tok in p_json.get("tokens", []):
            pron_breakdowns.append(tok)

    semantic_alternatives: list[str] = []
    coaching_tips_vi: list[str] = []
    latencies: list[float] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_tokens = 0
    telemetry_provider = "gemini"
    telemetry_model = ""

    for am in assistant_msgs:
        meta = am.grammar_feedback_json or {}
        sf = (meta.get("structured_feedback") or {}).get("semantic_feedback") or {}
        for alt in sf.get("natural_alternatives") or []:
            if isinstance(alt, str) and alt.strip():
                semantic_alternatives.append(alt.strip())
        if sf.get("coaching_tip_vi"):
            coaching_tips_vi.append(str(sf["coaching_tip_vi"]))
        tel = meta.get("turn_telemetry") or {}
        if tel:
            latencies.append(float(tel.get("llm_latency_ms") or 0.0))
            total_prompt_tokens += int(tel.get("prompt_tokens") or 0)
            total_completion_tokens += int(tel.get("completion_tokens") or 0)
            total_tokens += int(tel.get("total_tokens") or 0)
            telemetry_provider = str(tel.get("provider") or telemetry_provider)
            telemetry_model = str(tel.get("model") or telemetry_model)

    if total_turns == 0:
        avg_pron = 0.0
        avg_wpm = 0
        mistakes_count = 0
        grammar_score = 0.0
        lexical_score = 0.0
        overall_score = 0.0
    else:
        avg_pron = round(sum(pron_scores) / len(pron_scores), 1) if pron_scores else 0.0
        avg_wpm = int(sum(wpm_values) / len(wpm_values)) if wpm_values else 0
        mistakes_count = sum(1 for c in grammar_corrections if c["has_mistake"])
        grammar_score = max(50.0, round(94.0 - mistakes_count * 10.0, 1))
        if conv.language_code == "zh":
            unique_units = len({ch for m in user_msgs for ch in m.transcript_text if "\u4e00" <= ch <= "\u9fff"})
        else:
            unique_units = len({w.lower().strip(".,!?") for m in user_msgs for w in m.transcript_text.split() if w.strip()})
        lexical_score = min(95.0, round(65.0 + min(unique_units, 30) * 1.0, 1))
        overall_score = round((avg_pron + grammar_score + lexical_score) / 3.0, 1)

    suggested_vocab = await _extract_session_vocabulary(
        db=db,
        user_id=user_id,
        conv=conv,
        user_msgs=user_msgs,
        assistant_msgs=assistant_msgs,
        grammar_corrections=grammar_corrections,
        semantic_alternatives=semantic_alternatives,
    )

    if conv.language_code == "zh":
        exam_rubric = {
            "system": "HSKK Speaking Text-Heuristic Practice Estimate (Non-Acoustic)",
            "text_rule_and_tone_reference": f"{avg_pron}/100",
            "grammatical_word_order_svo": f"{grammar_score}/100",
            "lexical_appropriateness_hsk3": f"{lexical_score}/100",
            "estimated_hskk_grade": "Text-Heuristic Practice (> 60/100 target)",
        }
        coach_summary_vi = (
            f"Bạn đã hoàn thành {total_turns} lượt phản xạ tiếng Trung với tốc độ ước tính {avg_wpm} âm tiết/phút. "
            f"Điểm luyện tập văn bản & quy tắc Pinyin (Text Heuristic) đạt {avg_pron}% (chưa bật chấm âm thanh F0/DSP). "
            + (
                f"Hệ thống phát hiện {mistakes_count} lỗi cấu trúc câu/lượng từ và đã lưu vào Sổ cái lỗi sai để ôn tập."
                if mistakes_count > 0
                else "Cấu trúc câu SVO và cách dùng lượng từ của bạn rất chính xác!"
            )
        )
    else:
        est_band = round(min(8.5, max(5.0, (overall_score / 100.0) * 8.5)), 1) if total_turns > 0 else 0.0
        exam_rubric = {
            "system": "IELTS Speaking Text-Heuristic Practice Estimate (Non-Acoustic)",
            "estimated_overall_band": f"Band {est_band}" if total_turns > 0 else "N/A (0 turns)",
            "Fluency and Coherence": f"Band {round(est_band, 1)}" if total_turns > 0 else "N/A",
            "Lexical Resource": f"Band {round(est_band + 0.5 if est_band < 8.0 else est_band, 1)}" if total_turns > 0 else "N/A",
            "Grammatical Range and Accuracy": f"Band {round(max(5.0, est_band - (0.5 if mistakes_count else 0.0)), 1)}" if total_turns > 0 else "N/A",
            "Text Pattern Check (Non-Acoustic)": f"{avg_pron}/100",
        }
        coach_summary_vi = (
            f"Bạn đã thực hiện {total_turns} lượt hội thoại tiếng Anh với tốc độ ước tính {avg_wpm} WPM. "
            f"Điểm luyện tập văn bản & mẫu câu (Text Heuristic) đạt {avg_pron}% (chưa bật phân tích âm học DSP). "
            + (
                f"AI Tutor đã dùng kỹ thuật Implicit Recasting để sửa {mistakes_count} lỗi ngữ pháp và cập nhật vào Sổ cái lỗi sai."
                if mistakes_count > 0
                else "Ngữ pháp và từ vựng của bạn rất tự nhiên, mạch lạc!"
            )
        )

    session_structured_feedback = {
        "transcription": {
            "total_turns": total_turns,
            "total_audio_duration_ms": sum(m.audio_duration_ms for m in user_msgs),
            "source": "browser_web_speech_api",
        },
        "grammar_correction": {
            "has_errors": mistakes_count > 0,
            "total_errors": mistakes_count,
            "corrections": grammar_corrections,
        },
        "semantic_feedback": {
            "natural_alternatives": list(dict.fromkeys(semantic_alternatives))[:6],
            "coaching_tips_vi": list(dict.fromkeys(coaching_tips_vi))[:4],
        },
        "pronunciation_assessment": PronunciationAssessmentLayer().model_dump(mode="json"),
    }

    session_telemetry = {
        "turns_with_telemetry": len(latencies),
        "avg_llm_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "prompt_tokens": total_prompt_tokens,
        "completion_tokens": total_completion_tokens,
        "total_tokens": total_tokens,
        "provider": telemetry_provider,
        "model": telemetry_model,
    }

    conv.status = "completed"
    report_obj = PostSessionDiagnosticReportSchema(
        conversation_id=conv.id,
        language_code=conv.language_code,  # type: ignore[arg-type]
        assessment_mode="text_heuristic_practice",
        acoustic_dsp_available=False,
        mode=conv.mode,  # type: ignore[arg-type]
        scenario_title=conv.scenario_title,
        target_level=conv.target_level,
        total_turns=total_turns,
        duration_seconds=max(45, conv.duration_seconds),
        overall_score=overall_score,
        pronunciation_or_tone_score=avg_pron,
        grammar_accuracy_score=grammar_score,
        lexical_resource_score=lexical_score,
        fluency_wpm=avg_wpm,
        hesitation_rate_label="Thấp (Phản xạ tự nhiên)" if mistakes_count <= 1 else "Trung bình",
        exam_rubric_breakdown=exam_rubric,
        coach_summary_vi=coach_summary_vi,
        grammar_and_vocab_corrections=grammar_corrections,
        pronunciation_and_tone_breakdown=pron_breakdowns,
        suggested_vocabulary=suggested_vocab,
        structured_feedback=session_structured_feedback,
        turn_telemetry=session_telemetry,
    )

    existing_meta = dict(conv.post_session_report_json or {})
    existing_meta.update(report_obj.model_dump(mode="json"))
    conv.post_session_report_json = existing_meta
    await db.commit()

    return report_obj


async def save_voice_vocab_to_fsrs(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: SaveVoiceVocabToFSRSRequest,
) -> SaveVoiceVocabToFSRSResponse:
    """Save a suggested vocabulary item from AI Voice Tutor directly into the user's FSRS deck."""
    vocab = (
        await db.execute(
            select(Vocabulary).where(
                Vocabulary.language_code == payload.language_code,
                Vocabulary.term == payload.term,
            )
        )
    ).scalars().first()

    if not vocab:
        vocab = Vocabulary(
            language_code=payload.language_code,
            term=payload.term,
            phonetic=payload.phonetic,
            sino_vietnamese=payload.sino_vietnamese,
            part_of_speech=payload.part_of_speech,
            meaning_vi=payload.meaning_vi,
            meaning_en=payload.meaning_en or payload.meaning_vi,
            example_target=payload.example_target,
            example_phonetic="",
            example_vi=payload.example_vi,
            level_tag=payload.level_tag,
            metadata_json={"source": "ai_voice_session"},
        )
        db.add(vocab)
        await db.flush()

    uv = (
        await db.execute(
            select(UserVocabulary).where(
                UserVocabulary.user_id == user_id,
                UserVocabulary.vocabulary_id == vocab.id,
            )
        )
    ).scalars().first()

    if not uv:
        uv = UserVocabulary(
            user_id=user_id,
            vocabulary_id=vocab.id,
            state=0,
            stability=2.0,
            difficulty=4.5,
            reps=0,
            lapses=0,
            due_at=datetime.now(timezone.utc),
            source_type="ai_voice_session",
        )
        db.add(uv)
        await db.commit()
        await db.refresh(uv)
        msg = f"Đã thêm từ '{vocab.term}' vào hàng đợi ôn tập FSRS thành công!"
    else:
        uv.due_at = datetime.now(timezone.utc)
        await db.commit()
        msg = f"Từ '{vocab.term}' đã có trong kho FSRS và được ưu tiên ôn tập hôm nay!"

    return SaveVoiceVocabToFSRSResponse(
        user_vocabulary_id=uv.id,
        vocabulary_id=vocab.id,
        term=vocab.term,
        status_message_vi=msg,
    )
