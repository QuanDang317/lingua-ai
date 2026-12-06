# LinguaAI — Adaptive Language Learning & FSRS v4.5 Exam Platform (English & Mandarin)

LinguaAI is a bilingual (**English** & **Mandarin Chinese**) adaptive learning monorepo built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL / SQLite**, **Redis**, and **Next.js 14 (TypeScript)**. It combines an FSRS v4.5 spaced-repetition scheduler, 6-axis diagnostic analytics, open curriculum roadmaps with gatekeeper assessments, mock exam simulators (TOEIC, IELTS, HSK 3.0 / 2.0), and a text-heuristic speaking practice studio.

> Vietnamese documentation from earlier project milestones is preserved in [`README.vi.md`](./README.vi.md).

---

## Architecture

```mermaid
flowchart LR
    Browser["Next.js 14 Frontend (App Router)<br/>In-Memory Token + HttpOnly Cookies<br/>Web Speech API (Client Audio)"]
    API["FastAPI Backend (/api/v1)<br/>JWT Auth, Rate Limiter, REST + WebSocket"]
    Services["Core Learning Engines<br/>FSRS v4.5 • Gatekeeper & Remediation<br/>Exam Simulators • Text-Heuristic Practice"]
    DB["PostgreSQL 16 (Prod) / Async SQLite (Dev)"]
    Cache["Redis 7 / In-Memory Fallback"]
    LLM["Optional Gemini / OpenAI API"]

    Browser -- "REST (Cookie + Bearer)" --> API
    Browser -- "WS (Sec-WebSocket-Protocol / Cookie)" --> API
    API --> Services
    Services --> DB
    Services --> Cache
    Services -. "Optional if API key set" .-> LLM
```

---

## Honest Feature Matrix

| Module | Status | Implementation Notes |
| :--- | :--- | :--- |
| **Auth & Session Security** | Implemented & Tested | Bcrypt password hashing, JWT (`access` / `refresh` claim checks), production `JWT_SECRET_KEY` validation (`>= 32` chars), dev-only `/auth/demo-login`, login rate limiter (`429`), DB-backed refresh-token `jti` rotation & logout revocation (`revoked_tokens`), HttpOnly cookies + in-memory access token. |
| **Open Roadmap & Gatekeeper Assessment** | Implemented & Tested | All seeded English (CEFR A1–C2) and Mandarin (Pinyin, HSK 3.0 / 2.0) lessons are directly accessible on `/roadmap` and submittable; `>= 80%` unlocks next milestone progress while `< 80%` records mistakes and triggers targeted remediation drills. |
| **FSRS v4.5 Spaced Repetition (`/vocabulary`)** | Implemented & Tested | 17-weight DSR scheduler (`compute_retrievability`, `compute_next_fsrs_parameters`), review logs, and per-user due queues. |
| **Listening, Reading & Writing Lab** | Implemented & Tested | Dictation & comprehension tracks, Chinese compound word segmentation, Hanzi stroke practice canvas, sentence reordering, and rubric-based writing evaluation (with optional Gemini API enhancement). |
| **Exam Preparation Center (`/exams`)** | Implemented & Tested | Timed TOEIC (`10–990`), IELTS Academic (`1.0–9.0`), HSK 3.0 (`300`), and HSK 2.0 (`300`) mock tests with cross-reference mapping and persistent `ExamAttempt` history. |
| **Adaptive Hub & Mistake Ledger (`/analytics`)** | Implemented & Tested | 6-axis skill radar, multi-skill placement test, structured `learning_mistakes` tracking, and targeted remediation sessions. |
| **Dictionary & Phrase Lookup (`/dictionary`)** | Implemented & Tested | Local SQLite/Postgres vocabulary search, curated sentence map, and token breakdown (`ENABLE_UNOFFICIAL_TRANSLATE_FALLBACK` disabled by default). |
| **Speaking Practice Studio (`/speaking`)** | Text-Heuristic Mode | Conversational WebSocket / REST turn engine with implicit grammar recasting and deterministic text-rule feedback (`assessment_mode: "text_heuristic_practice"`, `acoustic_dsp_available: false`). Browser microphone input uses client-side Web Speech API if supported by the browser. |
| **Server-Side Acoustic DSP / Neural TTS / Whisper STT** | Experimental Stub / Roadmap | No Whisper STT, F0 pitch contour DSP, or server neural TTS is bundled. `/api/v1/voice/tts` and `/api/tts` return `501 Not Implemented`; `/api/v1/voice/pronunciation-status` returns `status: "experimental_stub"` with `overall_score: null`. |

---

## Security Hardening Summary

- **Startup Secret Enforcement:** Non-development environments (`APP_ENV != "development"`) reject default, weak, or `< 32`-character `JWT_SECRET_KEY` values at startup.
- **Dev-Only Demo Login:** `POST /api/v1/auth/demo-login` returns `403 Forbidden` whenever `APP_ENV != "development"`.
- **Rate Limiting & Token Revocation:** `POST /api/v1/auth/login` enforces a bounded sliding-window rate limiter (`429 Too Many Requests` + `Retry-After`). Refresh tokens use single-use rotation and `POST /api/v1/auth/logout` persists revoked `jti` claims in `revoked_tokens`.
- **WebSocket Authentication & Ownership:** `/api/v1/voice/ws/{conversation_id}` rejects URL `?token=` query strings, rejects refresh tokens (`type != "access"`), and verifies both user identity and `AIConversation.user_id` ownership **before** calling `websocket.accept()`. Credentials are sent via `Sec-WebSocket-Protocol` (`["bearer", token]`), `Authorization` header, or HttpOnly cookie.
- **No `localStorage` JWT Persistence:** The Next.js client keeps access tokens in module memory only and sends HttpOnly cookies (`credentials: "include"`).

---

## Known Limitations

- **Single-Process Rate Limiter:** The login sliding-window rate limiter is stored in bounded process memory; multi-worker deployments should back it with shared Redis `INCR`/`EXPIRE` counters.
- **Cookie CSRF Scope:** Browser sessions rely on `SameSite=Lax` HttpOnly cookies and an explicit CORS origin allowlist (`FRONTEND_URL`) rather than a separate double-submit CSRF token; cross-site top-level state-changing requests are not used.
- **Speech Recognition & Audio Playback:** Client audio uses the browser's `SpeechRecognition` and `speechSynthesis` APIs, which depend on browser/OS voice packs and microphone permissions.
- **Local Dev Seed Credentials:** In `APP_ENV=development`, `ensure_database_seeded()` creates a demo account (`learner@lingua.ai` / `LinguaAI@2026`). Do not run development seed defaults unchanged in public production deployments.

---

## Local & Docker Setup

### 1. Environment Configuration

```bash
cp .env.example .env
# In production (APP_ENV=production), set a strong >= 32-char JWT_SECRET_KEY.
```

### 2. Local Development

**Backend (`apps/api`):**
```bash
cd apps/api
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend (`apps/web`):**
```bash
cd apps/web
npm ci
npm run dev
```

### 3. Production Docker Compose

```bash
# Ensure .env has APP_ENV=production and a strong JWT_SECRET_KEY (>= 32 chars)
docker compose up --build
```
The frontend image (`apps/web/Dockerfile`) builds a production Next.js bundle (`npm run build`) and serves it with `npm run start`.

---

## Testing

All backend tests run strictly against an isolated in-memory SQLite database (`sqlite+aiosqlite:///:memory:`) and never modify `linguaai_dev.db`.

```bash
# Backend pytest suite (Phases 1-6 E2E + Open Roadmap + Security Hardening)
cd apps/api
pytest -v

# Frontend TypeScript check & production build
cd apps/web
npx tsc --noEmit
npm run build
```

Optional vocabulary ingestion CLI (no hardcoded user paths):
```bash
python apps/api/scripts/ingest_real_materials.py --toeic-pdf /path/to/toeic.pdf
```
