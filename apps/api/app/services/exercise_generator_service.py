"""Dynamic AI exercise generator & evaluator backed by GeminiClient + PostgreSQL/SQLite persistence."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any, Literal
import uuid

from pydantic import BaseModel, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import GeminiJSONResult, GeminiValidationError, gemini_client
from app.core.config import settings
from app.core.redis import cache_store
from app.models.generated_exercise import GeneratedExercise
from app.models.progress import LearningMistake, SkillAssessment
from app.schemas.skills import (
    GenerationMeta,
    ListeningDictationBlank,
    ListeningQuizQuestion,
    ListeningSentenceSegment,
    ListeningTrackItem,
    ReadingComprehensionQuestion,
    ReadingPassageItem,
    SegmentedWordToken,
    WritingCorrectionHighlight,
    WritingTaskPrompt,
)
from app.schemas.voice import (
    CueCardPrompt,
    SampleUtteranceOption,
    VoiceModeType,
    VoiceScenarioPreset,
)

SkillType = Literal["listening", "speaking", "reading", "writing"]

HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
ENGLISH_WORD_RE = re.compile(r"[A-Za-z]{2,}")
PLACEHOLDER_GIBBERISH_RE = re.compile(
    r"(lorem\s+ipsum|\bTODO\b|\bTBD\b|\bplaceholder\b|\[insert\s+[^\]]*\])",
    re.IGNORECASE,
)

VOICE_MODE_LABELS: dict[str, str] = {
    "free_talk": "1. Free Talk & Open AI Discussion",
    "daily_scenario": "2. Daily Conversation (Tình huống Thực tế)",
    "roleplay": "3. Roleplay (Nhập vai Nhân vật)",
    "ielts_speaking": "4. IELTS Speaking Simulator",
    "toeic_speaking": "5. TOEIC Speaking Simulator",
    "hskk_speaking": "6. Chinese Speaking & HSKK Simulator",
}


# ------------------------------------------------------------------------------
# Strict Gemini Output Validation Models
# ------------------------------------------------------------------------------
class _GeminiListeningSentence(BaseModel):
    speaker: str
    start_sec: float = 0.0
    end_sec: float = 6.0
    text_target: str
    phonetic: str = ""
    sino_vietnamese: str | None = None
    translation_vi: str = ""
    acoustic_note_vi: str = "Ngữ điệu tự nhiên bản xứ."


class _GeminiListeningBlank(BaseModel):
    sentence_prefix: str
    sentence_suffix: str
    expected_word: str
    phonetic_hint: str = ""
    meaning_vi: str = ""
    skill_tag: str = "listening_decoding"
    acoustic_reason_vi: str = ""

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data: Any) -> Any:
        if isinstance(data, dict) and "expected_word" not in data and "answer" in data:
            data = {**data, "expected_word": data["answer"]}
        return data


class _GeminiQuizQuestion(BaseModel):
    question_type: Literal["comprehension", "tone_or_phoneme_discrimination"] = "comprehension"
    prompt: str
    audio_focus_text: str | None = None
    options: list[str]
    correct_answer: str
    skill_tag: str = "listening_comprehension"
    explanation_vi: str = ""

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data: Any) -> Any:
        if isinstance(data, dict) and "correct_answer" not in data and "correct_option" in data:
            data = {**data, "correct_answer": data["correct_option"]}
        return data


class _GeminiListeningPayload(BaseModel):
    category: str
    title: str
    summary_vi: str
    level_code: str = "B1"
    hsk2_equivalent: str | None = None
    duration_seconds: int = 40
    sentences: list[_GeminiListeningSentence]
    dictation_blanks: list[_GeminiListeningBlank]
    quiz_questions: list[_GeminiQuizQuestion]
    key_vocabulary: list[dict[str, Any]] = Field(default_factory=list)


class _GeminiSpeakingPayload(BaseModel):
    mode: VoiceModeType = "daily_scenario"
    mode_label: str | None = None
    title: str
    subtitle_vi: str = ""
    objective: str = ""
    target_level: str = "B1"
    ai_persona: str
    opening_line_target: str
    opening_line_phonetic: str = ""
    opening_line_vi: str = ""
    cue_card: CueCardPrompt | None = None
    sample_utterances: list[SampleUtteranceOption]
    target_vocabulary: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        copied = dict(data)
        if "opening_line_target" not in copied and "opening_line" in copied:
            copied["opening_line_target"] = copied["opening_line"]
        if not str(copied.get("objective", "")).strip() and str(copied.get("subtitle_vi", "")).strip():
            copied["objective"] = copied["subtitle_vi"]
        if not str(copied.get("subtitle_vi", "")).strip() and str(copied.get("objective", "")).strip():
            copied["subtitle_vi"] = copied["objective"]
        return copied


class _GeminiReadingQuestion(BaseModel):
    prompt: str
    options: list[str]
    correct_answer: str
    evidence_quote: str = ""
    explanation_vi: str = ""
    skill_tag: str = "reading_comprehension"

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data: Any) -> Any:
        if isinstance(data, dict) and "correct_answer" not in data and "correct_option" in data:
            data = {**data, "correct_answer": data["correct_option"]}
        return data


class _GeminiReadingPayload(BaseModel):
    category: str
    level_code: str = "B1"
    hsk2_equivalent: str | None = None
    title: str
    subtitle_vi: str = ""
    estimated_minutes: int = 4
    paragraphs_raw: list[str]
    translations_vi: list[str]
    questions: list[_GeminiReadingQuestion]
    key_vocabulary: list[dict[str, Any]] = Field(default_factory=list)


class _GeminiWritingPayload(BaseModel):
    task_type: str = "Essay Writing"
    title: str
    level_code: str = "B1"
    instructions_vi: str = ""
    prompt: str
    min_words: int = 60
    max_words: int = 250
    scoring_criteria: list[str]
    sample_outline: list[str]
    sample_student_draft: str = ""

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        copied = dict(data)
        if "prompt" not in copied and "prompt_text" in copied:
            copied["prompt"] = copied["prompt_text"]
        if "min_words" not in copied and "min_words_or_chars" in copied:
            copied["min_words"] = copied["min_words_or_chars"]
        if "max_words" not in copied and "max_words_or_chars" in copied:
            copied["max_words"] = copied["max_words_or_chars"]
        if "scoring_criteria" not in copied and "rubric_criteria" in copied:
            copied["scoring_criteria"] = copied["rubric_criteria"]
        return copied


class _GeminiWritingEvaluationPayload(BaseModel):
    overall_score_100: float
    estimated_band_or_level: str
    rubric_scores: dict[str, str]
    coach_feedback_vi: str
    corrections: list[WritingCorrectionHighlight]
    upgraded_model_version: str
    upgraded_translation_vi: str

    @model_validator(mode="before")
    @classmethod
    def _normalize_rubric_scores(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        copied = dict(data)
        raw_rubric = copied.get("rubric_scores")
        if isinstance(raw_rubric, dict):
            normalized: dict[str, str] = {}
            for k, v in raw_rubric.items():
                if isinstance(v, dict):
                    normalized[str(k)] = " — ".join(str(x).strip() for x in v.values() if str(x).strip())
                elif isinstance(v, list):
                    normalized[str(k)] = ", ".join(str(x).strip() for x in v if str(x).strip())
                else:
                    normalized[str(k)] = str(v)
            copied["rubric_scores"] = normalized
        return copied


@dataclass(slots=True)
class _LearnerContext:
    level_code: str
    weakness_tags: list[str]
    weakness_notes: list[str]
    weakness_signature: str
    existing_hashes: set[str]
    existing_titles_norm: set[str]
    avoid_titles: list[str]


# ------------------------------------------------------------------------------
# Helpers: Normalization, Hashing, Validation & Segmentation
# ------------------------------------------------------------------------------
def _normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def _compute_content_hash(title: str, body: str) -> str:
    canonical = f"{_normalize_text(title)}|{_normalize_text(body)}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _validate_language_and_sanity(language_code: str, target_text: str, field_label: str) -> None:
    cleaned = target_text.strip()
    if not cleaned:
        raise GeminiValidationError(f"Empty {field_label} in Gemini output.")
    if PLACEHOLDER_GIBBERISH_RE.search(cleaned):
        raise GeminiValidationError(f"Placeholder gibberish detected in {field_label}.")
    if language_code == "zh":
        if not HANZI_RE.search(cleaned):
            raise GeminiValidationError(f"Chinese content missing Hanzi characters in {field_label}.")
    else:
        if not ENGLISH_WORD_RE.search(cleaned):
            raise GeminiValidationError(f"English content missing valid English words in {field_label}.")


def _validate_mcq_options(options: list[str], correct_answer: str, label: str) -> tuple[list[str], str]:
    cleaned_options = [o.strip() for o in options if o and o.strip()]
    distinct = list(dict.fromkeys(cleaned_options))
    if len(distinct) < 3:
        raise GeminiValidationError(f"{label} must contain at least 3 distinct non-empty options.")
    correct = correct_answer.strip()
    if correct not in distinct:
        raise GeminiValidationError(f"{label} correct_answer must match one of the options.")
    return distinct, correct


def _segment_paragraphs(
    language_code: str,
    paragraphs_raw: list[str],
    key_vocabulary: list[dict[str, Any]],
) -> list[list[SegmentedWordToken]]:
    vocab_map: dict[str, dict[str, Any]] = {}
    for item in key_vocabulary:
        if not isinstance(item, dict):
            continue
        term = str(item.get("token") or item.get("term") or "").strip()
        if term:
            vocab_map[term.lower() if language_code == "en" else term] = item

    sorted_zh_terms = sorted(vocab_map.keys(), key=len, reverse=True)
    punct_set = set("，。！？；：、“”‘’（）(),.!?;:\"'")
    result: list[list[SegmentedWordToken]] = []

    for para in paragraphs_raw:
        tokens: list[SegmentedWordToken] = []
        if language_code == "zh":
            i = 0
            n = len(para)
            while i < n:
                ch = para[i]
                if ch.isspace():
                    i += 1
                    continue
                if ch in punct_set:
                    tokens.append(SegmentedWordToken(token=ch, is_punctuation=True))
                    i += 1
                    continue
                matched_term = None
                for term in sorted_zh_terms:
                    if term and para.startswith(term, i):
                        matched_term = term
                        break
                if matched_term:
                    meta = vocab_map[matched_term]
                    tokens.append(
                        SegmentedWordToken(
                            token=matched_term,
                            is_punctuation=False,
                            phonetic=str(meta.get("phonetic", "")),
                            sino_vietnamese=meta.get("sino_vietnamese"),
                            part_of_speech=str(meta.get("part_of_speech", "")),
                            meaning_vi=str(meta.get("meaning_vi", "")),
                            meaning_en=str(meta.get("meaning_en", "")),
                            grammar_in_context_vi=str(meta.get("grammar_in_context_vi", "")),
                            level_tag=str(meta.get("level_tag", "")),
                        )
                    )
                    i += len(matched_term)
                else:
                    tokens.append(SegmentedWordToken(token=ch, is_punctuation=False))
                    i += 1
        else:
            for raw_tok in re.findall(r"[A-Za-z0-9'-]+|[.,!?;:\"'()]", para):
                if raw_tok in punct_set:
                    tokens.append(SegmentedWordToken(token=raw_tok, is_punctuation=True))
                else:
                    meta = vocab_map.get(raw_tok.lower(), {})
                    tokens.append(
                        SegmentedWordToken(
                            token=raw_tok,
                            is_punctuation=False,
                            phonetic=str(meta.get("phonetic", "")),
                            part_of_speech=str(meta.get("part_of_speech", "")),
                            meaning_vi=str(meta.get("meaning_vi", "")),
                            meaning_en=str(meta.get("meaning_en", "")),
                            grammar_in_context_vi=str(meta.get("grammar_in_context_vi", "")),
                            level_tag=str(meta.get("level_tag", "")),
                        )
                    )
        result.append(tokens)
    return result


def _to_generation_meta(res: GeminiJSONResult, *, cached: bool | None = None) -> GenerationMeta:
    return GenerationMeta(
        provider="gemini",
        model_name=res.model_name,
        prompt_tokens=res.prompt_tokens,
        completion_tokens=res.completion_tokens,
        total_tokens=res.total_tokens,
        latency_ms=res.latency_ms,
        cached=res.cached if cached is None else cached,
    )


async def _load_learner_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    language_code: str,
    skill_type: SkillType,
    requested_level: str | None,
    exclude_ids: list[str],
) -> _LearnerContext:
    default_level = "B1" if language_code == "en" else "HSK 3.0 Band 2"
    skill_row = (
        await db.execute(
            select(SkillAssessment).where(
                SkillAssessment.user_id == user_id,
                SkillAssessment.language_code == language_code,
            )
        )
    ).scalar_one_or_none()
    level_code = (requested_level or "").strip() or (
        skill_row.current_level_code if skill_row and skill_row.current_level_code else default_level
    )

    mistakes = (
        await db.execute(
            select(LearningMistake)
            .where(
                LearningMistake.user_id == user_id,
                LearningMistake.language_code == language_code,
            )
            .order_by(LearningMistake.frequency.desc(), LearningMistake.last_occurred_at.desc())
            .limit(5)
        )
    ).scalars().all()
    weakness_tags = [m.category_tag for m in mistakes if m.category_tag]
    weakness_notes = [
        f"{m.category_tag}: '{m.incorrect_input}' -> '{m.correct_suggestion}'"
        for m in mistakes
    ]
    if weakness_tags:
        weakness_sig = hashlib.sha1(",".join(sorted(weakness_tags)).encode("utf-8")).hexdigest()[:10]
    else:
        weakness_sig = "none"

    existing_rows = (
        await db.execute(
            select(GeneratedExercise)
            .where(
                GeneratedExercise.user_id == user_id,
                GeneratedExercise.skill_type == skill_type,
                GeneratedExercise.language_code == language_code,
            )
            .order_by(GeneratedExercise.created_at.desc())
            .limit(30)
        )
    ).scalars().all()

    existing_hashes = {r.content_hash for r in existing_rows}
    existing_titles_norm = set()
    avoid_titles: list[str] = []
    excluded_set = set(exclude_ids or [])
    for r in existing_rows:
        title = str((r.payload_json or {}).get("title") or r.topic or "").strip()
        if title:
            existing_titles_norm.add(_normalize_text(title))
            if r.id in excluded_set or len(avoid_titles) < 8:
                avoid_titles.append(title)

    return _LearnerContext(
        level_code=level_code,
        weakness_tags=weakness_tags,
        weakness_notes=weakness_notes,
        weakness_signature=weakness_sig,
        existing_hashes=existing_hashes,
        existing_titles_norm=existing_titles_norm,
        avoid_titles=avoid_titles,
    )


def _build_cache_key(
    skill_type: SkillType,
    language_code: str,
    level_code: str,
    topic: str | None,
    weakness_signature: str,
) -> str:
    parts = [
        skill_type,
        language_code,
        _normalize_text(level_code).replace(" ", "_"),
        _normalize_text(topic or "general").replace(" ", "_"),
        weakness_signature,
    ]
    return "gemini:gen:" + ":".join(parts)


async def _persist_generated_exercise(
    db: AsyncSession,
    *,
    exercise_id: str,
    user_id: uuid.UUID,
    language_code: str,
    skill_type: SkillType,
    level_code: str,
    topic: str,
    content_hash: str,
    payload_dict: dict[str, Any],
    meta: GenerationMeta,
) -> None:
    row = GeneratedExercise(
        id=exercise_id,
        user_id=user_id,
        language_code=language_code,
        skill_type=skill_type,
        level_code=level_code[:60],
        topic=topic[:255],
        content_hash=content_hash,
        payload_json=payload_dict,
        provider_name="gemini",
        model_name=meta.model_name,
        prompt_tokens=meta.prompt_tokens,
        completion_tokens=meta.completion_tokens,
        total_tokens=meta.total_tokens,
        latency_ms=meta.latency_ms,
    )
    db.add(row)
    await db.commit()


async def _find_existing_by_hash(
    db: AsyncSession,
    user_id: uuid.UUID,
    skill_type: SkillType,
    language_code: str,
    content_hash: str,
) -> GeneratedExercise | None:
    return (
        await db.execute(
            select(GeneratedExercise)
            .where(
                GeneratedExercise.user_id == user_id,
                GeneratedExercise.skill_type == skill_type,
                GeneratedExercise.language_code == language_code,
                GeneratedExercise.content_hash == content_hash,
            )
            .order_by(GeneratedExercise.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def list_persisted_exercises(
    db: AsyncSession,
    user_id: uuid.UUID,
    skill_type: SkillType,
    language_code: str,
) -> list[GeneratedExercise]:
    return list(
        (
            await db.execute(
                select(GeneratedExercise)
                .where(
                    GeneratedExercise.user_id == user_id,
                    GeneratedExercise.skill_type == skill_type,
                    GeneratedExercise.language_code == language_code,
                )
                .order_by(GeneratedExercise.created_at.desc())
                .limit(50)
            )
        ).scalars().all()
    )


async def get_persisted_exercise_by_id(
    db: AsyncSession,
    user_id: uuid.UUID,
    skill_type: SkillType,
    exercise_id: str,
) -> GeneratedExercise | None:
    return (
        await db.execute(
            select(GeneratedExercise).where(
                GeneratedExercise.id == exercise_id,
                GeneratedExercise.user_id == user_id,
                GeneratedExercise.skill_type == skill_type,
            )
        )
    ).scalar_one_or_none()


async def _resolve_cached_exercise(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    skill_type: SkillType,
    language_code: str,
    cache_key: str,
    model_cls: type[BaseModel],
    builder: Any,
    id_prefix: str,
    topic: str | None,
    level_fallback: str,
) -> Any | None:
    cached_raw = await cache_store.get(cache_key)
    if not cached_raw:
        return None
    cached_envelope = json.loads(cached_raw)
    content_hash = cached_envelope.get("_content_hash", "")
    if content_hash:
        existing = await _find_existing_by_hash(db, user_id, skill_type, language_code, content_hash)
        if existing:
            item = model_cls.model_validate(existing.payload_json)
            if getattr(item, "generation_meta", None):
                item.generation_meta.cached = True
            return item

    raw_data = cached_envelope.get("raw")
    if not isinstance(raw_data, dict):
        return None
    exercise_id = f"{id_prefix}_{language_code}_{uuid.uuid4().hex[:10]}"
    cached_meta = GenerationMeta(
        provider="gemini",
        model_name=str(cached_envelope.get("model_name") or settings.resolved_gemini_model),
        cached=True,
    )
    item, new_hash = builder(raw_data, language_code, exercise_id, cached_meta)
    await _persist_generated_exercise(
        db,
        exercise_id=exercise_id,
        user_id=user_id,
        language_code=language_code,
        skill_type=skill_type,
        level_code=getattr(item, "level_code", None) or getattr(item, "target_level", level_fallback),
        topic=topic or item.title,
        content_hash=new_hash,
        payload_dict=item.model_dump(mode="json"),
        meta=cached_meta,
    )
    return item


# ------------------------------------------------------------------------------
# 1. LISTENING GENERATION
# ------------------------------------------------------------------------------
def _validate_and_build_listening(
    raw_data: dict[str, Any],
    language_code: str,
    track_id: str,
    meta: GenerationMeta,
) -> tuple[ListeningTrackItem, str]:
    try:
        parsed = _GeminiListeningPayload.model_validate(raw_data)
    except ValidationError as exc:
        raise GeminiValidationError(f"Listening payload schema invalid: {exc.errors()[0]['msg']}") from exc

    if not parsed.title.strip() or not parsed.summary_vi.strip():
        raise GeminiValidationError("Listening track must have non-empty title and summary_vi.")
    if len(parsed.sentences) < 3:
        raise GeminiValidationError("Listening track must contain at least 3 transcript segments.")
    if len(parsed.dictation_blanks) < 2:
        raise GeminiValidationError("Listening track must contain at least 2 dictation blanks.")
    if len(parsed.quiz_questions) < 2:
        raise GeminiValidationError("Listening track must contain at least 2 quiz questions.")

    transcript = " ".join(s.text_target.strip() for s in parsed.sentences if s.text_target.strip())
    if len([s for s in parsed.sentences if s.text_target.strip()]) < 3:
        raise GeminiValidationError("Listening transcript segments must be non-empty.")

    _validate_language_and_sanity(language_code, f"{parsed.title} {transcript}", "listening transcript")

    transcript_cmp = transcript if language_code == "zh" else transcript.lower()
    blanks: list[ListeningDictationBlank] = []
    for idx, b in enumerate(parsed.dictation_blanks):
        ans = b.expected_word.strip()
        if not ans:
            raise GeminiValidationError("Dictation blank expected_word cannot be empty.")
        ans_cmp = ans if language_code == "zh" else ans.lower()
        if ans_cmp not in transcript_cmp:
            raise GeminiValidationError(
                f"Dictation blank answer '{ans}' does not appear in transcript."
            )
        blanks.append(
            ListeningDictationBlank(
                blank_id=f"{track_id}-b{idx + 1}",
                sentence_prefix=b.sentence_prefix,
                sentence_suffix=b.sentence_suffix,
                expected_word=ans,
                phonetic_hint=b.phonetic_hint,
                meaning_vi=b.meaning_vi,
                skill_tag=b.skill_tag,
                acoustic_reason_vi=b.acoustic_reason_vi or "Chú ý nối âm và trọng âm trong ngữ cảnh câu.",
            )
        )

    quizzes: list[ListeningQuizQuestion] = []
    for idx, q in enumerate(parsed.quiz_questions):
        opts, correct = _validate_mcq_options(q.options, q.correct_answer, f"Listening quiz #{idx + 1}")
        quizzes.append(
            ListeningQuizQuestion(
                question_id=f"{track_id}-q{idx + 1}",
                question_type=q.question_type,
                prompt=q.prompt.strip(),
                audio_focus_text=q.audio_focus_text,
                options=opts,
                correct_answer=correct,
                skill_tag=q.skill_tag,
                explanation_vi=q.explanation_vi or "Dựa vào nội dung hội thoại trong bài nghe.",
            )
        )

    segments = [
        ListeningSentenceSegment(
            index=idx,
            speaker=s.speaker.strip() or f"Speaker {idx + 1}",
            start_sec=s.start_sec if s.end_sec > s.start_sec else float(idx * 8),
            end_sec=s.end_sec if s.end_sec > s.start_sec else float((idx + 1) * 8),
            text_target=s.text_target.strip(),
            phonetic=s.phonetic.strip(),
            sino_vietnamese=s.sino_vietnamese,
            translation_vi=s.translation_vi.strip(),
            acoustic_note_vi=s.acoustic_note_vi.strip() or "Ngữ điệu tự nhiên bản xứ.",
        )
        for idx, s in enumerate(parsed.sentences)
    ]

    item = ListeningTrackItem(
        track_id=track_id,
        language_code="zh" if language_code == "zh" else "en",
        level_code=parsed.level_code.strip() or "B1",
        hsk2_equivalent=parsed.hsk2_equivalent,
        category=parsed.category.strip(),
        title=parsed.title.strip(),
        summary_vi=parsed.summary_vi.strip(),
        duration_seconds=max(20, int(parsed.duration_seconds)),
        sentences=segments,
        dictation_blanks=blanks,
        quiz_questions=quizzes,
        key_vocabulary=parsed.key_vocabulary,
        generation_meta=meta,
    )
    return item, _compute_content_hash(item.title, transcript)


async def generate_listening_exercise(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    language_code: str,
    topic: str | None = None,
    level_code: str | None = None,
    exclude_ids: list[str] | None = None,
    force_new: bool = False,
) -> ListeningTrackItem:
    lang = "zh" if language_code == "zh" else "en"
    excluded = exclude_ids or []
    ctx = await _load_learner_context(db, user_id, lang, "listening", level_code, excluded)
    cache_key = _build_cache_key("listening", lang, ctx.level_code, topic, ctx.weakness_signature)

    if not force_new and not excluded:
        cached_item = await _resolve_cached_exercise(
            db,
            user_id=user_id,
            skill_type="listening",
            language_code=lang,
            cache_key=cache_key,
            model_cls=ListeningTrackItem,
            builder=_validate_and_build_listening,
            id_prefix="gen_listen",
            topic=topic,
            level_fallback=ctx.level_code,
        )
        if cached_item is not None:
            return cached_item

    phonetic_desc = "Pinyin with tone marks and optional sino_vietnamese" if lang == "zh" else "IPA phonetic transcription"
    for attempt in range(2):
        avoid_block = (
            f"\nSTRICTLY AVOID repeating or closely paraphrasing these prior titles/topics: {ctx.avoid_titles}"
            if (ctx.avoid_titles or attempt > 0)
            else ""
        )
        lang_rule = (
            "IMPORTANT: Write 'title', 'sentences[*].text_target', and 'dictation_blanks[*].expected_word' in Simplified Chinese Hanzi (汉字), NOT Pinyin-only or English.\n"
            if lang == "zh"
            else ""
        )
        prompt = (
            f"Create a {'Chinese Mandarin (HSK)' if lang == 'zh' else 'English'} listening dialogue exercise "
            f"for a Vietnamese learner at level '{ctx.level_code}'.\n"
            f"{lang_rule}"
            f"Requested topic: {topic or 'Choose an engaging practical or exam-relevant scenario'}.\n"
            f"Learner weak areas to weave in naturally: {ctx.weakness_notes or ['general fluency']}.{avoid_block}\n\n"
            "Return STRICT JSON with keys:\n"
            "- category (string), title (string), summary_vi (Vietnamese summary), level_code (string), "
            "hsk2_equivalent (string or null), duration_seconds (int)\n"
            f"- sentences (array of >= 4 objects with: speaker, start_sec, end_sec, text_target, phonetic [{phonetic_desc}], sino_vietnamese, translation_vi, acoustic_note_vi)\n"
            "- dictation_blanks (array of >= 2 objects with: sentence_prefix, sentence_suffix, expected_word [EXACT substring appearing in sentences.text_target], phonetic_hint, meaning_vi, skill_tag, acoustic_reason_vi)\n"
            "- quiz_questions (array of >= 2 objects with: question_type ['comprehension' or 'tone_or_phoneme_discrimination'], prompt, audio_focus_text, options [4 distinct strings], correct_answer [exact match in options], skill_tag, explanation_vi)\n"
            "- key_vocabulary (array of >= 3 objects with term, phonetic, meaning_vi)"
        )
        res = await gemini_client.generate_json(
            prompt=prompt,
            user_id=user_id,
            temperature=0.7 if attempt == 0 else 0.9,
        )
        track_id = f"gen_listen_{lang}_{uuid.uuid4().hex[:10]}"
        meta = _to_generation_meta(res, cached=False)
        item, content_hash = _validate_and_build_listening(res.data, lang, track_id, meta)

        if content_hash in ctx.existing_hashes or _normalize_text(item.title) in ctx.existing_titles_norm:
            ctx.avoid_titles.append(item.title)
            if attempt == 0:
                continue
            raise GeminiValidationError("Generated listening exercise duplicated an existing exercise.")

        payload_dict = item.model_dump(mode="json")
        await _persist_generated_exercise(
            db,
            exercise_id=track_id,
            user_id=user_id,
            language_code=lang,
            skill_type="listening",
            level_code=item.level_code,
            topic=topic or item.title,
            content_hash=content_hash,
            payload_dict=payload_dict,
            meta=meta,
        )
        if not force_new and not excluded:
            await cache_store.set(
                cache_key,
                {"raw": res.data, "_content_hash": content_hash, "model_name": res.model_name},
                expire_seconds=settings.GEMINI_CACHE_TTL_SECONDS,
            )
        return item

    raise GeminiValidationError("Unable to generate a unique listening exercise.")


# ------------------------------------------------------------------------------
# 2. SPEAKING SCENARIO GENERATION
# ------------------------------------------------------------------------------
def _validate_and_build_speaking(
    raw_data: dict[str, Any],
    language_code: str,
    scenario_id: str,
    meta: GenerationMeta,
) -> tuple[VoiceScenarioPreset, str]:
    try:
        parsed = _GeminiSpeakingPayload.model_validate(raw_data)
    except ValidationError as exc:
        raise GeminiValidationError(f"Speaking payload schema invalid: {exc.errors()[0]['msg']}") from exc

    if not parsed.title.strip() or not parsed.ai_persona.strip():
        raise GeminiValidationError("Speaking scenario requires non-empty title and ai_persona.")
    objective = (parsed.objective or parsed.subtitle_vi).strip()
    if not objective:
        raise GeminiValidationError("Speaking scenario requires non-empty objective.")
    if not parsed.opening_line_target.strip():
        raise GeminiValidationError("Speaking scenario requires non-empty opening_line.")
    if len(parsed.sample_utterances) < 2 or any(not s.spoken_text.strip() for s in parsed.sample_utterances):
        raise GeminiValidationError("Speaking scenario requires at least 2 sample_utterances.")
    if len(parsed.target_vocabulary) < 3:
        raise GeminiValidationError("Speaking scenario requires at least 3 target_vocabulary items.")

    _validate_language_and_sanity(
        language_code,
        f"{parsed.title} {parsed.opening_line_target} {parsed.sample_utterances[0].spoken_text}",
        "speaking scenario",
    )

    mode_label = (parsed.mode_label or "").strip() or VOICE_MODE_LABELS.get(parsed.mode, parsed.mode)
    preset = VoiceScenarioPreset(
        scenario_id=scenario_id,
        language_code="zh" if language_code == "zh" else "en",
        mode=parsed.mode,
        mode_label=mode_label,
        title=parsed.title.strip(),
        subtitle_vi=(parsed.subtitle_vi or objective).strip(),
        objective=objective,
        target_level=parsed.target_level.strip() or "B1",
        ai_persona=parsed.ai_persona.strip(),
        opening_line_target=parsed.opening_line_target.strip(),
        opening_line_phonetic=parsed.opening_line_phonetic.strip(),
        opening_line_vi=parsed.opening_line_vi.strip(),
        cue_card=parsed.cue_card,
        sample_utterances=parsed.sample_utterances,
        target_vocabulary=parsed.target_vocabulary,
        generation_meta=meta,
    )
    return preset, _compute_content_hash(preset.title, preset.opening_line_target)


async def generate_speaking_scenario(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    language_code: str,
    mode: str | None = None,
    topic: str | None = None,
    level_code: str | None = None,
    exclude_ids: list[str] | None = None,
    force_new: bool = False,
) -> VoiceScenarioPreset:
    lang = "zh" if language_code == "zh" else "en"
    excluded = exclude_ids or []
    ctx = await _load_learner_context(db, user_id, lang, "speaking", level_code, excluded)
    target_mode = mode if mode in VOICE_MODE_LABELS else ("hskk_speaking" if lang == "zh" else "daily_scenario")
    cache_key = _build_cache_key(
        "speaking", lang, ctx.level_code, f"{target_mode}:{topic or 'general'}", ctx.weakness_signature
    )

    if not force_new and not excluded:
        cached_item = await _resolve_cached_exercise(
            db,
            user_id=user_id,
            skill_type="speaking",
            language_code=lang,
            cache_key=cache_key,
            model_cls=VoiceScenarioPreset,
            builder=_validate_and_build_speaking,
            id_prefix="gen_speak",
            topic=topic,
            level_fallback=ctx.level_code,
        )
        if cached_item is not None:
            return cached_item

    for attempt in range(2):
        avoid_block = (
            f"\nSTRICTLY AVOID repeating these prior scenario titles: {ctx.avoid_titles}"
            if (ctx.avoid_titles or attempt > 0)
            else ""
        )
        prompt = (
            f"Create an interactive {'Chinese Mandarin' if lang == 'zh' else 'English'} AI speaking practice scenario "
            f"for mode '{target_mode}' at level '{ctx.level_code}' for a Vietnamese learner.\n"
            f"Requested topic: {topic or 'Choose an engaging practical or exam speaking topic'}.\n"
            f"Learner weak areas: {ctx.weakness_notes or ['conversational fluency']}.{avoid_block}\n\n"
            "Return STRICT JSON with keys:\n"
            f"- mode ('{target_mode}'), mode_label (string), title (string), subtitle_vi (Vietnamese description), "
            "objective (learning objective in Vietnamese), target_level (string), ai_persona (role/character name)\n"
            "- opening_line (natural first turn spoken by the AI in target language), "
            "opening_line_phonetic (Pinyin/IPA), opening_line_vi (Vietnamese translation)\n"
            "- cue_card (object with: topic_title, prep_time_seconds, speak_time_seconds, bullet_points [array of 3-4 strings], exam_note_vi)\n"
            "- sample_utterances (array of >= 2 objects with: label_vi, spoken_text, phonetic_hint, simulated_audio_note)\n"
            "- target_vocabulary (array of >= 3 objects with: term, phonetic, meaning_vi)"
        )
        res = await gemini_client.generate_json(
            prompt=prompt,
            user_id=user_id,
            temperature=0.75 if attempt == 0 else 0.9,
        )
        scenario_id = f"gen_speak_{lang}_{uuid.uuid4().hex[:10]}"
        meta = _to_generation_meta(res, cached=False)
        preset, content_hash = _validate_and_build_speaking(res.data, lang, scenario_id, meta)

        if content_hash in ctx.existing_hashes or _normalize_text(preset.title) in ctx.existing_titles_norm:
            ctx.avoid_titles.append(preset.title)
            if attempt == 0:
                continue
            raise GeminiValidationError("Generated speaking scenario duplicated an existing scenario.")

        payload_dict = preset.model_dump(mode="json")
        await _persist_generated_exercise(
            db,
            exercise_id=scenario_id,
            user_id=user_id,
            language_code=lang,
            skill_type="speaking",
            level_code=preset.target_level,
            topic=topic or preset.title,
            content_hash=content_hash,
            payload_dict=payload_dict,
            meta=meta,
        )
        if not force_new and not excluded:
            await cache_store.set(
                cache_key,
                {"raw": res.data, "_content_hash": content_hash, "model_name": res.model_name},
                expire_seconds=settings.GEMINI_CACHE_TTL_SECONDS,
            )
        return preset

    raise GeminiValidationError("Unable to generate a unique speaking scenario.")


# ------------------------------------------------------------------------------
# 3. READING PASSAGE GENERATION
# ------------------------------------------------------------------------------
def _validate_and_build_reading(
    raw_data: dict[str, Any],
    language_code: str,
    passage_id: str,
    meta: GenerationMeta,
) -> tuple[ReadingPassageItem, str]:
    try:
        parsed = _GeminiReadingPayload.model_validate(raw_data)
    except ValidationError as exc:
        raise GeminiValidationError(f"Reading payload schema invalid: {exc.errors()[0]['msg']}") from exc

    paragraphs = [p.strip() for p in parsed.paragraphs_raw if p and p.strip()]
    if not parsed.title.strip():
        raise GeminiValidationError("Reading passage must have a non-empty title.")
    if len(paragraphs) < 2:
        raise GeminiValidationError("Reading passage must have at least 2 non-empty paragraphs.")
    if len(parsed.questions) < 3:
        raise GeminiValidationError("Reading passage must have at least 3 comprehension questions.")

    full_text = " ".join(paragraphs)
    _validate_language_and_sanity(language_code, f"{parsed.title} {full_text}", "reading passage")

    questions: list[ReadingComprehensionQuestion] = []
    for idx, q in enumerate(parsed.questions):
        opts, correct = _validate_mcq_options(q.options, q.correct_answer, f"Reading question #{idx + 1}")
        questions.append(
            ReadingComprehensionQuestion(
                question_id=f"{passage_id}-q{idx + 1}",
                prompt=q.prompt.strip(),
                options=opts,
                correct_answer=correct,
                evidence_quote=q.evidence_quote.strip() or paragraphs[0][:80],
                explanation_vi=q.explanation_vi.strip() or "Xem câu dẫn chứng trong đoạn văn.",
                skill_tag=q.skill_tag.strip() or "reading_comprehension",
            )
        )

    translations = [t.strip() for t in parsed.translations_vi if t and t.strip()]
    while len(translations) < len(paragraphs):
        translations.append("")

    segmented = _segment_paragraphs(language_code, paragraphs, parsed.key_vocabulary)

    item = ReadingPassageItem(
        passage_id=passage_id,
        language_code="zh" if language_code == "zh" else "en",
        category=parsed.category.strip() or "General Reading",
        level_code=parsed.level_code.strip() or "B1",
        hsk2_equivalent=parsed.hsk2_equivalent,
        title=parsed.title.strip(),
        subtitle_vi=parsed.subtitle_vi.strip() or parsed.title.strip(),
        estimated_minutes=max(2, int(parsed.estimated_minutes)),
        paragraphs_raw=paragraphs,
        segmented_tokens=segmented,
        translations_vi=translations[: len(paragraphs)],
        questions=questions,
        generation_meta=meta,
    )
    return item, _compute_content_hash(item.title, full_text)


async def generate_reading_passage(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    language_code: str,
    topic: str | None = None,
    level_code: str | None = None,
    exclude_ids: list[str] | None = None,
    force_new: bool = False,
) -> ReadingPassageItem:
    lang = "zh" if language_code == "zh" else "en"
    excluded = exclude_ids or []
    ctx = await _load_learner_context(db, user_id, lang, "reading", level_code, excluded)
    cache_key = _build_cache_key("reading", lang, ctx.level_code, topic, ctx.weakness_signature)

    if not force_new and not excluded:
        cached_item = await _resolve_cached_exercise(
            db,
            user_id=user_id,
            skill_type="reading",
            language_code=lang,
            cache_key=cache_key,
            model_cls=ReadingPassageItem,
            builder=_validate_and_build_reading,
            id_prefix="gen_read",
            topic=topic,
            level_fallback=ctx.level_code,
        )
        if cached_item is not None:
            return cached_item

    for attempt in range(2):
        avoid_block = (
            f"\nSTRICTLY AVOID repeating these prior passage titles: {ctx.avoid_titles}"
            if (ctx.avoid_titles or attempt > 0)
            else ""
        )
        lang_rule = (
            "IMPORTANT: Write 'title', 'paragraphs_raw', and 'key_vocabulary[*].token' in Simplified Chinese Hanzi (汉字), NOT Pinyin-only or English.\n"
            if lang == "zh"
            else ""
        )
        prompt = (
            f"Create an interactive {'Chinese Mandarin' if lang == 'zh' else 'English'} reading comprehension passage "
            f"at level '{ctx.level_code}' for a Vietnamese learner.\n"
            f"{lang_rule}"
            f"Requested topic: {topic or 'Choose an informative cultural, technology, or everyday life article'}.\n"
            f"Learner weak areas to reinforce: {ctx.weakness_notes or ['reading inference & vocabulary']}.{avoid_block}\n\n"
            "Return STRICT JSON with keys:\n"
            "- category (string), level_code (string), hsk2_equivalent (string or null), title (string), "
            "subtitle_vi (Vietnamese subtitle), estimated_minutes (int)\n"
            "- paragraphs_raw (array of >= 2 rich paragraphs in the target language)\n"
            "- translations_vi (array of Vietnamese translations matching paragraphs_raw)\n"
            "- questions (array of >= 3 objects with: prompt, options [4 distinct strings], correct_answer [exact match in options], evidence_quote, explanation_vi, skill_tag)\n"
            "- key_vocabulary (array of >= 5 objects appearing in paragraphs_raw with: token, phonetic, sino_vietnamese, part_of_speech, meaning_vi, meaning_en, grammar_in_context_vi, level_tag)"
        )
        res = await gemini_client.generate_json(
            prompt=prompt,
            user_id=user_id,
            temperature=0.7 if attempt == 0 else 0.9,
        )
        passage_id = f"gen_read_{lang}_{uuid.uuid4().hex[:10]}"
        meta = _to_generation_meta(res, cached=False)
        item, content_hash = _validate_and_build_reading(res.data, lang, passage_id, meta)

        if content_hash in ctx.existing_hashes or _normalize_text(item.title) in ctx.existing_titles_norm:
            ctx.avoid_titles.append(item.title)
            if attempt == 0:
                continue
            raise GeminiValidationError("Generated reading passage duplicated an existing passage.")

        payload_dict = item.model_dump(mode="json")
        await _persist_generated_exercise(
            db,
            exercise_id=passage_id,
            user_id=user_id,
            language_code=lang,
            skill_type="reading",
            level_code=item.level_code,
            topic=topic or item.title,
            content_hash=content_hash,
            payload_dict=payload_dict,
            meta=meta,
        )
        if not force_new and not excluded:
            await cache_store.set(
                cache_key,
                {"raw": res.data, "_content_hash": content_hash, "model_name": res.model_name},
                expire_seconds=settings.GEMINI_CACHE_TTL_SECONDS,
            )
        return item

    raise GeminiValidationError("Unable to generate a unique reading passage.")


# ------------------------------------------------------------------------------
# 4. WRITING PROMPT GENERATION
# ------------------------------------------------------------------------------
def _validate_and_build_writing(
    raw_data: dict[str, Any],
    language_code: str,
    task_id: str,
    meta: GenerationMeta,
) -> tuple[WritingTaskPrompt, str]:
    try:
        parsed = _GeminiWritingPayload.model_validate(raw_data)
    except ValidationError as exc:
        raise GeminiValidationError(f"Writing payload schema invalid: {exc.errors()[0]['msg']}") from exc

    if not parsed.title.strip() or not parsed.prompt.strip():
        raise GeminiValidationError("Writing task requires non-empty title and prompt.")
    if parsed.min_words <= 0 or parsed.min_words >= parsed.max_words:
        raise GeminiValidationError("Writing task must satisfy 0 < min_words < max_words.")

    criteria = [c.strip() for c in parsed.scoring_criteria if c and c.strip()]
    outline = [o.strip() for o in parsed.sample_outline if o and o.strip()]
    if len(criteria) < 2:
        raise GeminiValidationError("Writing task must include at least 2 scoring_criteria.")
    if len(outline) < 2:
        raise GeminiValidationError("Writing task must include at least 2 sample_outline bullets.")

    _validate_language_and_sanity(language_code, f"{parsed.title} {parsed.prompt}", "writing prompt")

    item = WritingTaskPrompt(
        task_id=task_id,
        language_code="zh" if language_code == "zh" else "en",
        task_type=parsed.task_type.strip() or ("HSK Writing" if language_code == "zh" else "Academic Essay"),
        title=parsed.title.strip(),
        level_code=parsed.level_code.strip() or "B1",
        instructions_vi=parsed.instructions_vi.strip() or f"Viết {parsed.min_words}–{parsed.max_words} từ/chữ theo chủ đề.",
        prompt_text=parsed.prompt.strip(),
        min_words_or_chars=parsed.min_words,
        max_words_or_chars=parsed.max_words,
        rubric_criteria=criteria,
        sample_outline=outline,
        sample_student_draft=parsed.sample_student_draft.strip(),
        generation_meta=meta,
    )
    return item, _compute_content_hash(item.title, item.prompt_text)


async def generate_writing_prompt(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    language_code: str,
    task_type: str | None = None,
    topic: str | None = None,
    level_code: str | None = None,
    exclude_ids: list[str] | None = None,
    force_new: bool = False,
) -> WritingTaskPrompt:
    lang = "zh" if language_code == "zh" else "en"
    excluded = exclude_ids or []
    ctx = await _load_learner_context(db, user_id, lang, "writing", level_code, excluded)
    cache_key = _build_cache_key(
        "writing", lang, ctx.level_code, f"{task_type or 'essay'}:{topic or 'general'}", ctx.weakness_signature
    )

    if not force_new and not excluded:
        cached_item = await _resolve_cached_exercise(
            db,
            user_id=user_id,
            skill_type="writing",
            language_code=lang,
            cache_key=cache_key,
            model_cls=WritingTaskPrompt,
            builder=_validate_and_build_writing,
            id_prefix="gen_write",
            topic=topic,
            level_fallback=ctx.level_code,
        )
        if cached_item is not None:
            return cached_item

    for attempt in range(2):
        avoid_block = (
            f"\nSTRICTLY AVOID repeating these prior writing titles: {ctx.avoid_titles}"
            if (ctx.avoid_titles or attempt > 0)
            else ""
        )
        prompt = (
            f"Create a {'Chinese Mandarin (HSK)' if lang == 'zh' else 'English (IELTS/TOEIC)'} writing prompt "
            f"at level '{ctx.level_code}' for a Vietnamese learner.\n"
            f"Task type: {task_type or ('HSK Essay' if lang == 'zh' else 'IELTS Writing Task 2')}.\n"
            f"Requested topic: {topic or 'Choose a fresh real-world or exam-relevant topic'}.\n"
            f"Learner weak grammar areas to practice: {ctx.weakness_notes or ['cohesion & grammar accuracy']}.{avoid_block}\n\n"
            "Return STRICT JSON with keys:\n"
            "- task_type (string), title (string), level_code (string), instructions_vi (Vietnamese instructions)\n"
            "- prompt (writing prompt in the target language)\n"
            "- min_words (integer, e.g. 60), max_words (integer > min_words, e.g. 220)\n"
            "- scoring_criteria (array of 4 rubric criterion strings)\n"
            "- sample_outline (array of >= 3 outline bullet strings)\n"
            "- sample_student_draft (optional short draft in target language)"
        )
        res = await gemini_client.generate_json(
            prompt=prompt,
            user_id=user_id,
            temperature=0.75 if attempt == 0 else 0.9,
        )
        task_id = f"gen_write_{lang}_{uuid.uuid4().hex[:10]}"
        meta = _to_generation_meta(res, cached=False)
        item, content_hash = _validate_and_build_writing(res.data, lang, task_id, meta)

        if content_hash in ctx.existing_hashes or _normalize_text(item.title) in ctx.existing_titles_norm:
            ctx.avoid_titles.append(item.title)
            if attempt == 0:
                continue
            raise GeminiValidationError("Generated writing task duplicated an existing task.")

        payload_dict = item.model_dump(mode="json")
        await _persist_generated_exercise(
            db,
            exercise_id=task_id,
            user_id=user_id,
            language_code=lang,
            skill_type="writing",
            level_code=item.level_code,
            topic=topic or item.title,
            content_hash=content_hash,
            payload_dict=payload_dict,
            meta=meta,
        )
        if not force_new and not excluded:
            await cache_store.set(
                cache_key,
                {"raw": res.data, "_content_hash": content_hash, "model_name": res.model_name},
                expire_seconds=settings.GEMINI_CACHE_TTL_SECONDS,
            )
        return item

    raise GeminiValidationError("Unable to generate a unique writing task.")


# ------------------------------------------------------------------------------
# 5. WRITING EVALUATION WITH GEMINI
# ------------------------------------------------------------------------------
async def evaluate_writing_with_gemini(
    *,
    user_id: uuid.UUID,
    language_code: str,
    task_title: str,
    task_prompt: str,
    user_essay: str,
) -> tuple[_GeminiWritingEvaluationPayload, GenerationMeta]:
    lang = "zh" if language_code == "zh" else "en"
    prompt = (
        f"You are an expert {'HSK Mandarin' if lang == 'zh' else 'IELTS/TOEIC English'} Writing Examiner coaching a Vietnamese learner.\n"
        f"Task Title: {task_title}\n"
        f"Prompt: {task_prompt}\n"
        f"Student Essay:\n\"\"\"\n{user_essay}\n\"\"\"\n\n"
        "Evaluate the student's actual essay thoroughly and return STRICT JSON with:\n"
        "- overall_score_100 (float 0..100)\n"
        "- estimated_band_or_level (e.g. 'IELTS Band 7.0 (CEFR B2)' or 'HSK 3.0 Band 4')\n"
        "- rubric_scores (object with EXACTLY 4 rubric criterion keys mapped to PLAIN STRING values like \"7.5 / 9.0 — Nhận xét tiếng Việt\", NOT nested objects)\n"
        "- coach_feedback_vi (concise constructive Vietnamese feedback referencing the student's actual sentences)\n"
        "- corrections (array of >= 1 correction objects referencing actual snippets from the student's essay, each with: "
        "original_snippet, corrected_snippet, mistake_type, category_tag [snake_case tag], explanation_vi)\n"
        "- upgraded_model_version (rewritten high-scoring version of the student's essay preserving their ideas in the target language)\n"
        "- upgraded_translation_vi (Vietnamese translation of upgraded_model_version)"
    )
    res = await gemini_client.generate_json(
        prompt=prompt,
        user_id=user_id,
        temperature=0.3,
    )
    try:
        parsed = _GeminiWritingEvaluationPayload.model_validate(res.data)
    except ValidationError as exc:
        raise GeminiValidationError(f"Writing evaluation schema invalid: {exc.errors()[0]['msg']}") from exc

    if len(parsed.rubric_scores) < 2 or not parsed.coach_feedback_vi.strip():
        raise GeminiValidationError("Writing evaluation missing rubric_scores or coach_feedback_vi.")
    _validate_language_and_sanity(lang, parsed.upgraded_model_version, "upgraded_model_version")
    if not parsed.upgraded_translation_vi.strip():
        raise GeminiValidationError("Writing evaluation missing upgraded_translation_vi.")

    parsed.overall_score_100 = max(0.0, min(100.0, round(float(parsed.overall_score_100), 1)))
    return parsed, _to_generation_meta(res, cached=False)
