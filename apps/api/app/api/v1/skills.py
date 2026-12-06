from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import enforce_rate_limit
from app.models.user import User
from app.schemas.skills import (
    EvaluateHanziStrokeRequest,
    EvaluateHanziStrokeResponse,
    FSRSDeckOverviewResponse,
    GenerateListeningTrackRequest,
    GenerateReadingPassageRequest,
    GenerateWritingPromptRequest,
    ListeningTrackItem,
    ReadingPassageItem,
    SubmitFSRSReviewRequest,
    SubmitFSRSReviewResponse,
    SubmitListeningExerciseRequest,
    SubmitListeningExerciseResponse,
    SubmitReadingQuizRequest,
    SubmitReadingQuizResponse,
    SubmitWritingEvaluationRequest,
    SubmitWritingEvaluationResponse,
    WritingTaskPrompt,
)
from app.services.dictionary_service import (
    DictionaryEntryItem,
    TranslateAndAnalyzeRequest,
    TranslateAndAnalyzeResponse,
    search_dictionary_entries,
    translate_and_analyze_text,
)
from app.services.fsrs_service import get_fsrs_deck_overview, submit_fsrs_card_review
from app.services.listening_generator_service import generate_dynamic_listening_track
from app.services.skills_service import (
    evaluate_hanzi_stroke_practice,
    evaluate_writing_submission,
    generate_dynamic_reading_passage,
    generate_dynamic_writing_prompt,
    get_writing_catalog,
    list_listening_tracks,
    list_reading_passages,
    submit_listening_exercise,
    submit_reading_quiz,
)

router = APIRouter()


@router.post("/listening/generate", response_model=ListeningTrackItem)
async def generate_listening_track_endpoint(
    payload: GenerateListeningTrackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ListeningTrackItem:
    """Generate a brand new dynamic listening exercise with Gemini AI and persist to DB."""
    await enforce_rate_limit(
        key=f"ai_gen:{current_user.id}",
        max_requests=20,
        window_seconds=60,
        detail="Quá nhiều yêu cầu tạo bài tập AI. Vui lòng thử lại sau.",
    )
    return await generate_dynamic_listening_track(
        db=db,
        user_id=current_user.id,
        language_code=payload.language_code,
        topic=payload.topic,
        level_code=payload.level_code,
        exclude_track_ids=payload.exclude_ids,
        force_new=payload.force_new,
    )


@router.get("/dictionary/search", response_model=list[DictionaryEntryItem])
async def search_dictionary_endpoint(
    q: str = Query(default=""),
    lang: str = Query(default="all", pattern="^(all|en|zh)$"),
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> list[DictionaryEntryItem]:
    """Search bilingual Chinese & English dictionary by Hanzi, Pinyin, Sino-Vietnamese, English, or Vietnamese."""
    return await search_dictionary_entries(
        db=db, query=q, language_code=lang, limit=limit
    )


@router.post("/dictionary/translate", response_model=TranslateAndAnalyzeResponse)
async def translate_and_analyze_endpoint(
    payload: TranslateAndAnalyzeRequest,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> TranslateAndAnalyzeResponse:
    """Translate Chinese, English, or Vietnamese words/sentences with Pinyin/IPA and word-by-word breakdown."""
    return await translate_and_analyze_text(db=db, payload=payload)


@router.get("/listening/tracks", response_model=list[ListeningTrackItem])
async def get_listening_tracks_endpoint(
    lang: str = Query(default="en", pattern="^(en|zh)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ListeningTrackItem]:
    """List Smart Listening Lab tracks (persisted AI-generated + curated catalog)."""
    return await list_listening_tracks(language_code=lang, db=db, user_id=current_user.id)


@router.post("/listening/submit", response_model=SubmitListeningExerciseResponse)
async def submit_listening_endpoint(
    payload: SubmitListeningExerciseRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SubmitListeningExerciseResponse:
    """Submit dictation & listening quiz answers and receive AI Acoustic Decoding Diagnostics."""
    return await submit_listening_exercise(
        db=db, user_id=current_user.id, payload=payload
    )


@router.post("/reading/generate", response_model=ReadingPassageItem)
async def generate_reading_passage_endpoint(
    payload: GenerateReadingPassageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReadingPassageItem:
    """Generate a new interactive reading passage with Gemini AI and persist to DB."""
    await enforce_rate_limit(
        key=f"ai_gen:{current_user.id}",
        max_requests=20,
        window_seconds=60,
        detail="Quá nhiều yêu cầu tạo bài tập AI. Vui lòng thử lại sau.",
    )
    return await generate_dynamic_reading_passage(
        db=db,
        user_id=current_user.id,
        language_code=payload.language_code,
        topic=payload.topic,
        level_code=payload.level_code,
        exclude_ids=payload.exclude_ids,
        force_new=payload.force_new,
    )


@router.get("/reading/passages", response_model=list[ReadingPassageItem])
async def get_reading_passages_endpoint(
    lang: str = Query(default="en", pattern="^(en|zh)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ReadingPassageItem]:
    """List Interactive Reading passages (persisted AI-generated + curated catalog)."""
    return await list_reading_passages(language_code=lang, db=db, user_id=current_user.id)


@router.post("/reading/submit", response_model=SubmitReadingQuizResponse)
async def submit_reading_quiz_endpoint(
    payload: SubmitReadingQuizRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SubmitReadingQuizResponse:
    """Submit Reading Comprehension answers and receive evidence quote explanations."""
    return await submit_reading_quiz(db=db, user_id=current_user.id, payload=payload)


@router.post("/writing/generate", response_model=WritingTaskPrompt)
async def generate_writing_prompt_endpoint(
    payload: GenerateWritingPromptRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WritingTaskPrompt:
    """Generate a new AI Writing prompt tailored to learner level & weak spots and persist to DB."""
    await enforce_rate_limit(
        key=f"ai_gen:{current_user.id}",
        max_requests=20,
        window_seconds=60,
        detail="Quá nhiều yêu cầu tạo bài tập AI. Vui lòng thử lại sau.",
    )
    return await generate_dynamic_writing_prompt(
        db=db,
        user_id=current_user.id,
        language_code=payload.language_code,
        task_type=payload.task_type,
        topic=payload.topic,
        level_code=payload.level_code,
        exclude_ids=payload.exclude_ids,
        force_new=payload.force_new,
    )


@router.get("/writing/catalog")
async def get_writing_catalog_endpoint(
    lang: str = Query(default="en", pattern="^(en|zh)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """List AI Writing prompts (persisted AI-generated + catalog), Sentence Reordering & Hanzi Stroke specs."""
    return await get_writing_catalog(language_code=lang, db=db, user_id=current_user.id)


@router.post("/writing/evaluate", response_model=SubmitWritingEvaluationResponse)
async def evaluate_writing_endpoint(
    payload: SubmitWritingEvaluationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SubmitWritingEvaluationResponse:
    """Grade student essay with 4-criteria rubrics, inline grammar/lexical corrections & upgraded rewrite."""
    return await evaluate_writing_submission(
        db=db, user_id=current_user.id, payload=payload
    )


@router.post("/writing/hanzi-stroke", response_model=EvaluateHanziStrokeResponse)
async def evaluate_hanzi_stroke_endpoint(
    payload: EvaluateHanziStrokeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EvaluateHanziStrokeResponse:
    """Evaluate Chinese Hanzi stroke order practice and persist stroke order diagnostics."""
    return await evaluate_hanzi_stroke_practice(
        db=db, user_id=current_user.id, payload=payload
    )


@router.get("/fsrs/deck", response_model=FSRSDeckOverviewResponse)
async def get_fsrs_deck_endpoint(
    lang: str = Query(default="en", pattern="^(en|zh)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FSRSDeckOverviewResponse:
    """Get user's FSRS v4.5 Spaced Repetition vocabulary deck with live DSR metrics and interval previews."""
    return await get_fsrs_deck_overview(
        db=db, user_id=current_user.id, language_code=lang
    )


@router.post("/fsrs/review", response_model=SubmitFSRSReviewResponse)
async def submit_fsrs_review_endpoint(
    payload: SubmitFSRSReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SubmitFSRSReviewResponse:
    """Submit an FSRS flashcard rating (1=Again, 2=Hard, 3=Good, 4=Easy) and compute next schedule."""
    return await submit_fsrs_card_review(
        db=db, user_id=current_user.id, payload=payload
    )
