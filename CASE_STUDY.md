# LinguaAI — Engineering Case Study: Honest Adaptive Learning, Dynamic Gemini Generation & Cascaded Voice Architecture

This case study documents the engineering decisions, root-cause bug fixes, verified benchmarks, and explicit scope boundaries behind **LinguaAI**, a bilingual (**English** & **Mandarin Chinese**) adaptive learning platform built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL / Async SQLite**, **Redis**, and **Next.js 14**.

---

## 1. Adaptive Learning & Open Roadmap Consistency

### Problem
Strict sequential lesson locking (`locked` until the prior lesson passes `>= 80%`) caused two UX and engineering issues:
1. Placed or returning learners (e.g., B1 English or HSK 3.0 Band 2–3) were forced through foundational A1/Pinyin lessons before accessing relevant material.
2. Frontend and backend state could drift when `SkillAssessment` estimated a higher level while `LearningProgress` still held `locked` rows.

### Decision & Implementation
In [`apps/api/app/services/roadmap_service.py`](./apps/api/app/services/roadmap_service.py) (`ensure_user_progress_initialized`) and [`apps/api/app/services/dashboard_service.py`](./apps/api/app/services/dashboard_service.py):
- **Open Unlocked Roadmap:** All **12 courses** and **18 playable lessons** across English (CEFR A1–C2) and Mandarin (Pinyin + HSK 3.0 L1–L9 with HSK 2.0 cross-reference) initialize directly as `unlocked` (zero hard-locked lessons).
- **Preserved Mastery Tracking:** The `>= 80%` Gatekeeper assessment threshold remains active to mark lessons `completed` vs `needs_remediation`, record weak `skill_tags` into `learning_mistakes`, and trigger targeted remediation drills.
- **Level-Aligned Recommendation:** `get_dashboard_overview()` aligns `recommended_next_lesson` with the learner's active `SkillAssessment` level rather than always pointing at Lesson 1.

**Trade-off:** Giving learners immediate access to all 18 lessons trades strict linear enforcement for real-world usability by intermediate learners, while keeping mastery verification non-destructive via `LearningProgress.best_score` and `LearningMistake`.

---

## 2. FSRS v4.5 Live Retention Decay & Honest Zero-State Analytics

### Algorithm & Live Decay
In [`apps/api/app/services/fsrs_service.py`](./apps/api/app/services/fsrs_service.py), LinguaAI implements the **17-weight FSRS v4.5 DSR (Difficulty–Stability–Retrievability)** algorithm (`FSRS_W`):
- **Forgetting Curve:** `compute_retrievability(elapsed_days, stability)` computes $R(t, S) = (1 + t / (9 \cdot S))^{-1}$, clamped to `[1.0, 100.0]`.
- **Live Time Decay:** Rather than reading a stale cached percentage, both FSRS deck overviews and Dashboard metrics compute `elapsed_days` dynamically from `now - last_reviewed_at`, so predicted retention decays naturally over time between sessions.

### Mistake Ledger & Zero-State Honesty
- **Mistake Memory (`learning_mistakes`):** Every failed lesson question, remediation drill, or voice grammar issue upserts a categorized record (`mistake_type`, `category_tag`, `frequency`, `mastery_score`, `priority`).
- **Zero Fake Metrics:** Freshly registered users see an explicit `"Chưa có điểm đánh giá"` / zero-state Dashboard and Analytics view instead of hardcoded weekly study charts, fake achievement badges, or placeholder `75%` skill radar baselines.

---

## 3. Dynamic AI Exercise Generation Architecture & Benchmarks

### Pipeline Overview
Implemented in [`apps/api/app/services/exercise_generator_service.py`](./apps/api/app/services/exercise_generator_service.py) and [`apps/api/app/ai/gemini_client.py`](./apps/api/app/ai/gemini_client.py):

```mermaid
flowchart TD
    Req["POST /skills/{listening|reading|writing}/generate or /voice/generate-scenario"] --> RL["Sliding-Window Rate Limit (20/min) + Daily User Quota"]
    RL --> Cache{"Cache Hit? (Redis / Memory)"}
    Cache -- "Yes" --> HashLookup["Lookup content_hash in generated_exercises"]
    Cache -- "No" --> Prompt["Build Prompt + Learner Weak-Tag Context"]
    Prompt --> Gemini["GeminiClient (gemini-3.5-flash-lite, x-goog-api-key)<br/>Bounded Exponential Retry (0.5s, 1.2s)"]
    Gemini --> Valid["Pydantic v2 Schema + Domain Checks<br/>(Hanzi/EN Ratio, Gibberish Guard, MCQ Answer Verification)"]
    Valid --> Hash["SHA-256 Content Hash Deduplication"]
    Hash --> DB["Persist to generated_exercises (Alembic 0002)"]
    DB --> Resp["Return Payload + GenerationMeta (tokens, latency_ms, cached)"]
    Gemini -. "Key missing / 429 / Upstream fail" .-> Err["Honest HTTP 503 / 429 Error (Zero Fake Fallback)"]
```

### Key Reliability Controls
- **Authentication & Protocol:** Calls Gemini `v1beta/models/{model}:generateContent` using the `x-goog-api-key` header and `responseMimeType: "application/json"`.
- **Strict Validation:** Dedicated Pydantic v2 models (`_GeminiListeningPayload`, `_GeminiSpeakingPayload`, `_GeminiReadingPayload`, `_GeminiWritingPayload`) paired with `_validate_language_and_sanity()` (verifying Hanzi presence for `zh`, English token presence for `en`, rejecting placeholder strings) and `_validate_mcq_options()` (verifying `correct_answer` is present in `options`).
- **SHA-256 Deduplication & Persistence:** `_compute_content_hash()` prevents duplicate generations from re-cluttering the user's library, persisting validated exercises to `generated_exercises` (added via Alembic revision `0002_add_generated_exercises`).
- **No Silent Mock Fallback:** Missing `GEMINI_API_KEY` or upstream failures raise `GeminiUnavailableError` (HTTP `503`); exhausted per-user daily quotas (`GEMINI_DAILY_QUOTA_PER_USER`) raise `GeminiQuotaExceededError` (HTTP `429`).

### Verified Live Generation Benchmarks (`gemini-3.5-flash-lite`, HTTP 200)

| Skill & Language | Latency (ms) | Prompt Tokens | Completion Tokens | Total Tokens |
| :--- | :---: | :---: | :---: | :---: |
| **Listening (EN)** | `5190.6` | `341` | `1407` | `1748` |
| **Speaking (ZH)** | `3109.0` | `330` | `824` | `1154` |
| **Reading (EN)** | `3815.9` | `282` | `1293` | `1575` |
| **Writing (ZH)** | `2613.0` | `265` | `486` | `751` |

---

## 4. Real-Time Cascaded Voice Tutor & Root-Cause Fixes

### Why Gemini Live (`bidiGenerateContent`) Was Rejected
Before committing to a voice transport architecture, a live capability probe against the Gemini API (`v1beta` and `v1alpha`) confirmed **`0` models supporting `bidiGenerateContent`** for the active API key. Rather than shipping a broken stub or pretending native bidirectional audio existed, LinguaAI implements an **online-only cascaded real-time pipeline**:
1. **Capture & VAD:** Browser `getUserMedia` + `AudioContext` `AnalyserNode` computes live RMS energy (`SPEECH_RMS_THRESHOLD = 0.025`) for waveform visualization and speech detection.
2. **STT:** Browser `SpeechRecognition` (`interimResults=true`, EN/ZH) streams interim and final transcripts.
3. **Transport:** FastAPI WebSocket (`/api/v1/voice/ws/{conversation_id}`) with `Origin` CSWSH validation, subprotocol/header/cookie auth, and client exponential backoff reconnection (`MAX_WS_RECONNECT_ATTEMPTS = 5`).
4. **LLM & Active Memory Injection:** `process_voice_turn()` queries the user's top 3 unresolved `LearningMistake` rows (`mastery_score < 0.8`) and 6 recent turns, then calls `gemini-3.5-flash-lite` to return a conversational recast, grammar correction layer, and semantic alternatives.
5. **TTS & Telemetry:** Browser `speechSynthesis` (`onstart`/`onend`/`onerror` lifecycle + instant `cancel()` on barge-in) paired with a live HUD tracking p50/p95 and first-audio latency.

### Root-Cause Fix: Barge-in WebSocket Cancellation vs. SQLAlchemy Pool
- **Root Cause:** Cancelling an asyncio task running `process_voice_turn()` mid-flight while an `AsyncSession` held an open transaction risked interrupting SQLAlchemy's async connection/pool state during teardown.
- **Fix ([`voice_service.py`](./apps/api/app/services/voice_service.py#L521-L556) & [`voice.py`](./apps/api/app/api/v1/voice.py#L334-L353)):**
  1. Immediately after reading `AIConversation`, `LearningMistake`, and recent `ConversationMessage` rows, `process_voice_turn()` calls `await db.rollback()` to release the DB transaction cleanly **before** awaiting Gemini.
  2. The Gemini HTTP call runs inside `asyncio.wait({llm_task, cancel_wait}, return_when=asyncio.FIRST_COMPLETED)` driven by an `asyncio.Event` (`cancel_event`).
  3. On `client.barge_in`, the WebSocket gateway sets `cancel_event`, aborting only the HTTP task and leaving the SQLAlchemy connection pool completely untouched.

### Honest Pronunciation & TTS Boundary
- `/api/v1/voice/pronunciation-status` explicitly reports `overall_score: null`, `tone_accuracy_score: null`, `acoustic_dsp_available: false`, `gemini_live_available: false`, and `pronunciation_scoring_status: "UNSUPPORTED"`.
- `/api/v1/voice/tts` and `/api/tts` return HTTP `501 Not Implemented` (`status: "experimental_stub"`).

### Verified Voice Tutor Latency Benchmarks (`n=6` live turns: 3 EN + 3 ZH)

| Metric | Measured Result |
| :--- | :--- |
| **LLM p50 / p95** | `2054.3 ms` / `2633.6 ms` |
| **Server Total p50 / p95** | `2060.3 ms` / `2639.7 ms` (~`6 ms` server overhead) |
| **Average Tokens / Turn** | `1133.7` (range `977`–`1274`) |
| **Pronunciation Scoring Status** | `UNSUPPORTED` across all 6 turns |

---

## 5. Security Hardening & Production Infrastructure

Implemented across [`apps/api/app/core/security.py`](./apps/api/app/core/security.py), [`apps/api/app/main.py`](./apps/api/app/main.py), [`apps/api/app/api/v1/auth.py`](./apps/api/app/api/v1/auth.py), and [`apps/api/app/api/v1/voice.py`](./apps/api/app/api/v1/voice.py):

- **Password & Token Hygiene:** `bcrypt` (12 rounds), HS256 JWT tokens enforcing `type == "access"` vs `type == "refresh"`, single-use refresh rotation, DB-backed logout revocation (`revoked_tokens`), and startup validation rejecting weak or `< 32`-char `JWT_SECRET_KEY` values when `APP_ENV != "development"`.
- **Browser Session & CSRF Protection:** HttpOnly `SameSite=Lax` auth cookies + in-memory access token (never persisted to `localStorage`), paired with `_is_csrf_valid()` checking `Origin`/`Referer` against `get_allowed_origins()` on cookie-authenticated `POST`/`PUT`/`PATCH`/`DELETE` mutations.
- **Security Headers & Dev Guard:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Strict-Transport-Security` outside development, and `403 Forbidden` on `/api/v1/auth/demo-login` outside development.
- **WebSocket CSWSH Protection:** Rejects disallowed `Origin` headers, query-string tokens (`?token=`, `?access_token=`, `?jwt=`), non-access tokens, and unowned `conversation_id`s **before** calling `websocket.accept()`.
- **Rate Limiting:** Redis-backed atomic `incr_window()` with bounded in-memory sliding-window fallback (`SlidingWindowRateLimiter`) protecting `/login`, `/register`, `/refresh`, AI exercise/scenario generation, and WebSocket connections.
- **Containers & CI:** Non-root multi-stage Dockerfiles (`appuser` in API, `node` in Web) with `HEALTHCHECK` probes and GitHub Actions CI ([`.github/workflows/ci.yml`](./.github/workflows/ci.yml)) running `pytest`, `tsc --noEmit`, `next build`, and `docker compose config -q`.

---

## 6. Verified Limitations & Engineering Roadmap

| Limitation | Current State | Prerequisite to Ship Properly |
| :--- | :--- | :--- |
| **Gemini Live Native Audio** | `UNSUPPORTED` (`0` `bidiGenerateContent` models on active key) | Access to a live bidirectional multimodal audio model + PCM16 streaming WS frames |
| **Phoneme / Tone Acoustic Scoring** | `UNSUPPORTED` (`overall_score: null`, `acoustic_dsp_available: false`) | Labeled EN/ZH phoneme & tone corpus + forced alignment / GOP acoustic scoring model (or licensed Azure Speech Pronunciation Assessment) |
| **Server-Side Neural TTS** | `UNSUPPORTED` (HTTP `501` `experimental_stub`) | Configured neural TTS provider (e.g., Azure TTS / ElevenLabs / OpenAI TTS) with audio caching |
| **Hanzi Stroke-Order Verification** | `UNSUPPORTED` (canvas counts strokes only) | Stroke vector dataset (e.g., Make Me a Hanzi) + directional stroke-order matcher |
| **Offline Mode** | `UNSUPPORTED` | Local quantized LLM/STT/TTS runtimes (WebGPU / on-device) |
| **IELTS General & TOEIC Writing** | `UNSUPPORTED` | Dedicated exam rubrics, prompt banks, and timing modules |
| **Docker Live Runtime Verification** | **VERIFIED PASS** (PostgreSQL 16 + Redis 7 + non-root API/Web `healthy`; Alembic `0003_widen_cefr_columns` fixed real PostgreSQL `VARCHAR` truncation bugs caught during container acceptance; Playwright `11 passed, 0 failed` on Docker stack) | See [FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md) |
