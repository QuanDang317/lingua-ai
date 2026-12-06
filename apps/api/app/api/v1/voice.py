import asyncio
import contextlib
import logging
import time
from typing import Any
import uuid

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import AIProviderFactory
from app.ai.gemini_client import (
    GeminiClientError,
    GeminiQuotaExceededError,
    GeminiUnavailableError,
)
from app.api.deps import ACCESS_COOKIE_NAME, get_current_user
from app.core.config import get_allowed_origins, settings
import app.core.database as db_core
from app.core.database import get_db
from app.core.security import check_rate_limit, decode_access_token, enforce_rate_limit
from app.models.user import User
from app.models.voice import AIConversation
from app.schemas.voice import (
    GenerateSpeakingScenarioRequest,
    PostSessionDiagnosticReportSchema,
    ProcessVoiceTurnRequest,
    ProcessVoiceTurnResponse,
    SaveVoiceVocabToFSRSRequest,
    SaveVoiceVocabToFSRSResponse,
    StartVoiceSessionRequest,
    VoiceScenarioPreset,
    VoiceSessionDetailResponse,
)
from app.services.speaking_generator_service import generate_dynamic_speaking_scenario
from app.services.voice_service import (
    complete_session_and_build_report,
    get_voice_session_detail,
    list_voice_scenarios,
    process_voice_turn,
    save_voice_vocab_to_fsrs,
    start_voice_session,
)

router = APIRouter(prefix="/voice", tags=["AI Voice Tutor & Speaking Studio"])


@router.post("/generate-scenario", response_model=VoiceScenarioPreset)
async def generate_speaking_scenario_endpoint(
    payload: GenerateSpeakingScenarioRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VoiceScenarioPreset:
    """Generate a brand-new dynamic speaking practice scenario with Gemini AI and persist to DB."""
    await enforce_rate_limit(
        key=f"ai_gen:{current_user.id}",
        max_requests=20,
        window_seconds=60,
        detail="Quá nhiều yêu cầu tạo kịch bản AI. Vui lòng thử lại sau.",
    )
    return await generate_dynamic_speaking_scenario(
        db=db,
        user_id=current_user.id,
        language_code=payload.language_code,
        target_mode=payload.mode,
        topic=payload.topic,
        level_code=payload.level_code,
        exclude_scenario_ids=payload.exclude_ids,
        force_new=payload.force_new,
    )

@router.get("/tts")
async def tts_synthesize_endpoint(
    text: str = Query(..., min_length=1, max_length=500),
    lang: str = Query("zh", pattern="^(en|zh)$"),
) -> JSONResponse:
    """Server-side neural TTS is an unconfigured experimental stub; browser Web Speech API handles client audio."""
    _ = (text, lang)
    return JSONResponse(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        content={
            "status": "experimental_stub",
            "available": False,
            "detail": (
                "Server-side neural TTS synthesis is not implemented; "
                "client playback uses the browser Web Speech API when supported."
            ),
        },
    )


@router.get("/pronunciation-status")
async def pronunciation_status_endpoint(
    lang: str = Query("en", pattern="^(en|zh)$"),
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Report honest availability of acoustic phoneme/F0 DSP grading and cascaded voice pipeline."""
    provider = AIProviderFactory.get_pronunciation_provider()
    base = await provider.assess_utterance(
        language_code=lang,
        reference_text="",
        spoken_transcript="",
    )
    return {
        **base,
        "tone_accuracy_score": None,
        "gemini_live_available": False,
        "voice_pipeline": "browser_stt_gemini_llm_browser_tts",
        "pronunciation_scoring_status": "UNSUPPORTED",
        "gemini_model": settings.resolved_gemini_model,
    }


@router.get("/scenarios", response_model=list[VoiceScenarioPreset])
async def list_scenarios_endpoint(
    lang: str | None = Query(default=None, pattern="^(en|zh)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[VoiceScenarioPreset]:
    """List available AI Speaking Studio scenarios (persisted AI-generated + curated presets)."""
    target_lang = lang or current_user.profile.active_language_code
    return await list_voice_scenarios(target_lang, db=db, user_id=current_user.id)


@router.post("/sessions", response_model=VoiceSessionDetailResponse, status_code=201)
async def create_voice_session_endpoint(
    payload: StartVoiceSessionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VoiceSessionDetailResponse:
    """Start a new AI Voice Tutor session with Active Mistake Memory Injection."""
    return await start_voice_session(db=db, user_id=current_user.id, payload=payload)


@router.get("/sessions/{conversation_id}", response_model=VoiceSessionDetailResponse)
async def get_voice_session_endpoint(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VoiceSessionDetailResponse:
    return await get_voice_session_detail(
        db=db, user_id=current_user.id, conversation_id=conversation_id
    )


@router.post("/sessions/{conversation_id}/turn", response_model=ProcessVoiceTurnResponse)
async def process_voice_turn_endpoint(
    conversation_id: uuid.UUID,
    payload: ProcessVoiceTurnRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProcessVoiceTurnResponse:
    """Process a spoken turn using Dual-Path Architecture (Sync Tutor Reply + Async Acoustic/Grammar Diagnostic)."""
    return await process_voice_turn(
        db=db,
        user_id=current_user.id,
        conversation_id=conversation_id,
        payload=payload,
    )


@router.post(
    "/sessions/{conversation_id}/complete",
    response_model=PostSessionDiagnosticReportSchema,
)
async def complete_voice_session_endpoint(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PostSessionDiagnosticReportSchema:
    """End the voice session and generate the comprehensive Post-Session Diagnostic Report."""
    return await complete_session_and_build_report(
        db=db, user_id=current_user.id, conversation_id=conversation_id
    )


@router.post("/save-vocab-to-fsrs", response_model=SaveVoiceVocabToFSRSResponse)
async def save_vocab_to_fsrs_endpoint(
    payload: SaveVoiceVocabToFSRSRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SaveVoiceVocabToFSRSResponse:
    """Save a suggested vocabulary word/expression from the Voice Report into the learner's FSRS queue."""
    return await save_voice_vocab_to_fsrs(
        db=db, user_id=current_user.id, payload=payload
    )


def _extract_ws_credentials(websocket: WebSocket) -> tuple[str | None, str | None]:
    """Extract access token from Authorization header, Sec-WebSocket-Protocol, or HttpOnly cookie."""
    auth_header = websocket.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        tok = auth_header[7:].strip()
        if tok:
            return tok, None

    proto_header = websocket.headers.get("sec-websocket-protocol", "")
    if proto_header:
        parts = [p.strip() for p in proto_header.split(",") if p.strip()]
        if len(parts) >= 2 and parts[0].lower() == "bearer":
            return parts[1], parts[0]

    cookie_token = websocket.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token, None

    return None, None


async def _recv_ws_json(websocket: WebSocket) -> tuple[bool, Any]:
    """Receive one JSON object frame without tearing down the socket on malformed JSON."""
    try:
        raw_msg = await websocket.receive_json()
        if not isinstance(raw_msg, dict):
            return False, "Invalid message payload"
        return True, raw_msg
    except WebSocketDisconnect:
        raise
    except Exception:
        return False, "Invalid message payload"


@router.websocket("/ws/{conversation_id}")
async def voice_realtime_websocket_endpoint(
    websocket: WebSocket,
    conversation_id: uuid.UUID,
) -> None:
    """
    Bidirectional Speaking Practice WebSocket Gateway:
    - Enforces Origin allowlist (CSWSH protection) BEFORE `accept()`.
    - Rejects URL query-string tokens (`?token=`, `?access_token=`, `?jwt=`) and non-access tokens BEFORE `accept()`.
    - Verifies user identity and `conversation_id` ownership BEFORE `accept()`.
    - Supports `client.partial_transcript`, `client.audio_level`, `client.audio_chunk`,
      `client.barge_in`, `client.utterance`, and `ping`.
    """
    origin = websocket.headers.get("origin")
    if origin is not None and origin.strip().rstrip("/") not in get_allowed_origins():
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Origin not allowed",
        )
        return

    client_ip = websocket.client.host if websocket.client else "unknown"
    ws_retry_after = await check_rate_limit(
        key=f"ws_connect:{client_ip}",
        max_requests=30,
        window_seconds=60,
    )
    if ws_retry_after is not None:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Too many WebSocket connection attempts",
        )
        return

    if any(k in websocket.query_params for k in ("token", "access_token", "jwt")):
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Query-string JWT authentication is disabled",
        )
        return

    raw_token, accepted_subprotocol = _extract_ws_credentials(websocket)
    if not raw_token:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Missing access token",
        )
        return

    try:
        decoded = decode_access_token(raw_token)
        user_id = uuid.UUID(str(decoded["sub"]))
    except Exception:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Invalid or non-access JWT token",
        )
        return

    async with db_core.AsyncSessionLocal() as db:
        user = (
            await db.execute(
                select(User).where(User.id == user_id, User.is_active.is_(True))
            )
        ).scalar_one_or_none()
        if not user:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Invalid or inactive user",
            )
            return

        conv = (
            await db.execute(
                select(AIConversation).where(
                    AIConversation.id == conversation_id,
                    AIConversation.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if not conv:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Conversation not found or access denied",
            )
            return

    await websocket.accept(subprotocol=accepted_subprotocol)
    send_lock = asyncio.Lock()

    async def _send(payload: dict[str, Any]) -> None:
        async with send_lock:
            await websocket.send_json(payload)

    await _send(
        {
            "type": "server.connected",
            "conversation_id": str(conversation_id),
            "tutor_state": "idle",
            "voice_pipeline": "browser_stt_gemini_llm_browser_tts",
            "gemini_live_available": False,
            "pronunciation_scoring_status": "UNSUPPORTED",
            "message": "Connected to LinguaAI Cascaded Voice Tutor Gateway",
        }
    )

    inflight_task: asyncio.Task[None] | None = None
    inflight_cancel_event: asyncio.Event | None = None
    receive_task: asyncio.Task[tuple[bool, Any]] = asyncio.create_task(_recv_ws_json(websocket))

    async def _run_utterance(
        turn_payload: ProcessVoiceTurnRequest,
        client_sent_at_ms: Any,
        cancel_event: asyncio.Event,
    ) -> None:
        try:
            async with db_core.AsyncSessionLocal() as db:
                turn_res = await process_voice_turn(
                    db=db,
                    user_id=user_id,
                    conversation_id=conversation_id,
                    payload=turn_payload,
                    cancel_event=cancel_event,
                )
        except asyncio.CancelledError:
            return
        except GeminiQuotaExceededError as exc:
            await _send(
                {
                    "type": "server.error",
                    "code": "gemini_quota_exceeded",
                    "status_code": 429,
                    "message": str(exc.detail),
                    "retryable": False,
                    "client_sent_at_ms": client_sent_at_ms,
                }
            )
            return
        except GeminiUnavailableError as exc:
            await _send(
                {
                    "type": "server.error",
                    "code": "gemini_unavailable",
                    "status_code": 503,
                    "message": str(exc.detail),
                    "retryable": True,
                    "client_sent_at_ms": client_sent_at_ms,
                }
            )
            return
        except GeminiClientError as exc:
            await _send(
                {
                    "type": "server.error",
                    "code": "gemini_error",
                    "status_code": exc.status_code,
                    "message": str(exc.detail),
                    "retryable": exc.status_code >= 500,
                    "client_sent_at_ms": client_sent_at_ms,
                }
            )
            return
        except Exception:
            logger.exception("Voice WS turn processing failed")
            await _send(
                {
                    "type": "server.error",
                    "code": "internal_turn_error",
                    "status_code": 500,
                    "message": "Voice turn processing failed.",
                    "retryable": True,
                    "client_sent_at_ms": client_sent_at_ms,
                }
            )
            return

        turn_dump = turn_res.model_dump(mode="json")
        # Legacy Phase 2 frames preserved for backward compatibility
        await _send(
            {
                "type": "server.tutor_reply",
                "tutor_state": "speaking",
                "user_message": turn_dump["user_message"],
                "assistant_message": turn_dump["assistant_message"],
                "client_sent_at_ms": client_sent_at_ms,
            }
        )
        await _send(
            {
                "type": "server.turn_diagnostic",
                "pronunciation_diagnostic": turn_dump["pronunciation_diagnostic"],
                "grammar_diagnostic": turn_dump["grammar_diagnostic"],
                "recorded_mistake_tag": turn_dump["recorded_mistake_tag"],
            }
        )
        # Phase 3A unified turn result with 4-layer structured_feedback + real telemetry
        await _send(
            {
                "type": "server.turn_result",
                "tutor_state": "speaking",
                "conversation_id": turn_dump["conversation_id"],
                "client_sent_at_ms": client_sent_at_ms,
                "user_message": turn_dump["user_message"],
                "assistant_message": turn_dump["assistant_message"],
                "pronunciation_diagnostic": turn_dump["pronunciation_diagnostic"],
                "grammar_diagnostic": turn_dump["grammar_diagnostic"],
                "recorded_mistake_tag": turn_dump["recorded_mistake_tag"],
                "structured_feedback": turn_dump["structured_feedback"],
                "turn_telemetry": turn_dump["turn_telemetry"],
            }
        )

    try:
        while True:
            wait_set: set[asyncio.Task[Any]] = {receive_task}
            if inflight_task is not None and not inflight_task.done():
                wait_set.add(inflight_task)

            done, _ = await asyncio.wait(wait_set, return_when=asyncio.FIRST_COMPLETED)

            if inflight_task is not None and inflight_task in done:
                with contextlib.suppress(asyncio.CancelledError):
                    await inflight_task
                inflight_task = None

            if receive_task not in done:
                continue

            ok, raw_msg = receive_task.result()  # propagates WebSocketDisconnect
            receive_task = asyncio.create_task(_recv_ws_json(websocket))

            if not ok:
                await _send({"type": "error", "detail": str(raw_msg)})
                continue

            event_type = raw_msg.get("type", "")

            if event_type == "ping":
                await _send({"type": "pong"})
                continue

            if event_type == "client.barge_in":
                cancelled_inflight = False
                if inflight_task is not None and not inflight_task.done():
                    cancelled_inflight = True
                    if inflight_cancel_event is not None:
                        inflight_cancel_event.set()
                    with contextlib.suppress(asyncio.CancelledError):
                        await inflight_task
                    inflight_task = None
                    inflight_cancel_event = None
                await _send(
                    {
                        "type": "server.barge_in_ack",
                        "tutor_state": "listening",
                        "cancelled_inflight": cancelled_inflight,
                        "message": "AI audio playback cancelled immediately; listening to learner.",
                    }
                )
                continue

            if event_type == "client.partial_transcript":
                await _send(
                    {
                        "type": "server.partial_ack",
                        "tutor_state": "listening",
                        "text": str(raw_msg.get("text", "")),
                        "seq": raw_msg.get("seq"),
                        "server_ts_ms": int(time.time() * 1000),
                    }
                )
                continue

            if event_type in ("client.audio_level", "client.audio_chunk"):
                await _send(
                    {
                        "type": "server.vad_ack",
                        "tutor_state": "listening",
                        "rms_level": raw_msg.get("rms_level", 0.0 if event_type == "client.audio_level" else 0.45),
                        "is_speech": bool(raw_msg.get("is_speech", False)),
                        "seq": raw_msg.get("seq"),
                        "client_ts_ms": raw_msg.get("client_ts_ms"),
                        "server_ts_ms": int(time.time() * 1000),
                        "acoustic_dsp_available": False,
                    }
                )
                continue

            if event_type == "client.utterance":
                spoken_text = str(raw_msg.get("spoken_text", "")).strip()
                if not spoken_text:
                    continue

                client_sent_at_ms = raw_msg.get("client_sent_at_ms")
                try:
                    turn_payload = ProcessVoiceTurnRequest(
                        spoken_text=spoken_text,
                        audio_duration_ms=int(raw_msg.get("audio_duration_ms", 3200)),
                        speech_speed=float(raw_msg.get("speech_speed", 1.0)),
                        client_sent_at_ms=(
                            int(client_sent_at_ms) if client_sent_at_ms is not None else None
                        ),
                    )
                except (ValueError, TypeError, ValidationError):
                    await _send({"type": "error", "detail": "Invalid message payload"})
                    continue

                if inflight_task is not None and not inflight_task.done():
                    if inflight_cancel_event is not None:
                        inflight_cancel_event.set()
                    with contextlib.suppress(asyncio.CancelledError):
                        await inflight_task

                await _send(
                    {"type": "server.state_change", "tutor_state": "processing"}
                )
                inflight_cancel_event = asyncio.Event()
                inflight_task = asyncio.create_task(
                    _run_utterance(turn_payload, client_sent_at_ms, inflight_cancel_event)
                )
    except WebSocketDisconnect:
        return
    finally:
        if inflight_task is not None and not inflight_task.done():
            if inflight_cancel_event is not None:
                inflight_cancel_event.set()
            with contextlib.suppress(asyncio.CancelledError):
                await inflight_task
        if not receive_task.done():
            receive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, Exception):
                await receive_task
