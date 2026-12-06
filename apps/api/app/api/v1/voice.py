from typing import Any
import uuid

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import AIProviderFactory
from app.api.deps import ACCESS_COOKIE_NAME, get_current_user
from app.core.config import get_allowed_origins
import app.core.database as db_core
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User
from app.models.voice import AIConversation
from app.schemas.voice import (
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


class GenerateSpeakingScenarioRequest(BaseModel):
    language_code: str = "en"
    mode: str | None = None
    exclude_ids: list[str] = []


@router.post("/generate-scenario", response_model=VoiceScenarioPreset)
async def generate_speaking_scenario_endpoint(
    payload: GenerateSpeakingScenarioRequest,
    _current_user: User = Depends(get_current_user),
) -> VoiceScenarioPreset:
    """Generate a brand-new dynamic speaking practice scenario with cue cards and native prompts."""
    return generate_dynamic_speaking_scenario(
        language_code=payload.language_code,
        target_mode=payload.mode,
        exclude_scenario_ids=payload.exclude_ids,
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
    """Report honest availability of acoustic phoneme/F0 DSP grading (experimental stub unless external provider configured)."""
    provider = AIProviderFactory.get_pronunciation_provider()
    return await provider.assess_utterance(
        language_code=lang,
        reference_text="",
        spoken_transcript="",
    )


@router.get("/scenarios", response_model=list[VoiceScenarioPreset])
async def list_scenarios_endpoint(
    lang: str | None = Query(default=None, pattern="^(en|zh)$"),
    current_user: User = Depends(get_current_user),
) -> list[VoiceScenarioPreset]:
    """List available AI Speaking Studio scenarios across all 6 modes (Free Talk, Daily, Roleplay, IELTS, TOEIC, HSKK)."""
    target_lang = lang or current_user.profile.active_language_code
    return list_voice_scenarios(target_lang)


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
    - Supports `client.audio_chunk`, `client.barge_in`, `client.utterance`, and `ping`.
    """
    origin = websocket.headers.get("origin")
    if origin is not None and origin.strip().rstrip("/") not in get_allowed_origins():
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Origin not allowed",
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
    await websocket.send_json(
        {
            "type": "server.connected",
            "conversation_id": str(conversation_id),
            "tutor_state": "idle",
            "message": "Connected to LinguaAI Speaking Practice Gateway",
        }
    )

    try:
        while True:
            try:
                raw_msg = await websocket.receive_json()
                if not isinstance(raw_msg, dict):
                    raise ValueError("Payload must be a JSON object")
            except WebSocketDisconnect:
                raise
            except Exception:
                await websocket.send_json(
                    {"type": "error", "detail": "Invalid message payload"}
                )
                continue

            event_type = raw_msg.get("type", "")

            if event_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if event_type == "client.barge_in":
                await websocket.send_json(
                    {
                        "type": "server.barge_in_ack",
                        "tutor_state": "listening",
                        "message": "AI audio playback cancelled immediately; listening to learner.",
                    }
                )
                continue

            if event_type == "client.audio_chunk":
                await websocket.send_json(
                    {
                        "type": "server.vad_ack",
                        "tutor_state": "listening",
                        "rms_level": raw_msg.get("rms_level", 0.45),
                    }
                )
                continue

            if event_type == "client.utterance":
                spoken_text = str(raw_msg.get("spoken_text", "")).strip()
                if not spoken_text:
                    continue

                try:
                    turn_payload = ProcessVoiceTurnRequest(
                        spoken_text=spoken_text,
                        audio_duration_ms=int(raw_msg.get("audio_duration_ms", 3200)),
                        speech_speed=float(raw_msg.get("speech_speed", 1.0)),
                    )
                except (ValueError, TypeError, ValidationError):
                    await websocket.send_json(
                        {"type": "error", "detail": "Invalid message payload"}
                    )
                    continue

                await websocket.send_json(
                    {"type": "server.state_change", "tutor_state": "processing"}
                )

                async with db_core.AsyncSessionLocal() as db:
                    turn_res = await process_voice_turn(
                        db=db,
                        user_id=user_id,
                        conversation_id=conversation_id,
                        payload=turn_payload,
                    )

                # Path A: Conversational Reply
                await websocket.send_json(
                    {
                        "type": "server.tutor_reply",
                        "tutor_state": "speaking",
                        "user_message": turn_res.user_message.model_dump(mode="json"),
                        "assistant_message": turn_res.assistant_message.model_dump(mode="json"),
                    }
                )

                # Path B: Deterministic Text-Heuristic & Grammar Diagnostic Push
                await websocket.send_json(
                    {
                        "type": "server.turn_diagnostic",
                        "pronunciation_diagnostic": turn_res.pronunciation_diagnostic.model_dump(
                            mode="json"
                        ),
                        "grammar_diagnostic": turn_res.grammar_diagnostic.model_dump(
                            mode="json"
                        ),
                        "recorded_mistake_tag": turn_res.recorded_mistake_tag,
                    }
                )
    except WebSocketDisconnect:
        return
