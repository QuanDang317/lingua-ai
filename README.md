# LinguaAI — Bilingual Adaptive Language Learning & Cascaded AI Voice Tutor

**LinguaAI** is a full-stack bilingual (**English** & **Mandarin Chinese**) adaptive learning monorepo built with **Next.js 14 (TypeScript)**, **FastAPI (Async Python 3.12)**, **SQLAlchemy 2.0**, **PostgreSQL / Async SQLite**, **Redis**, and **Google Gemini (`gemini-3.5-flash-lite`)**.

It pairs an **FSRS v4.5** spaced-repetition engine, an open curriculum roadmap with `>= 80%` gatekeeper assessments, dynamic AI exercise generation across all 4 skills, a structured mistake memory ledger, and an online cascaded real-time voice tutor—while strictly enforcing honest capability boundaries (zero fake scores, zero hardcoded dashboard series, and explicit `UNSUPPORTED` disclosures where acoustic DSP or native audio models are unavailable).

> **Documentation Suite:** [Tiếng Việt (`README.vi.md`)](./README.vi.md) • [Engineering Case Study (`CASE_STUDY.md`)](./CASE_STUDY.md) • [System Architecture & Worklog (`ARCHITECTURE_AND_WORKLOG.md`)](./ARCHITECTURE_AND_WORKLOG.md)

---

## System Architecture

```mermaid
flowchart LR
    subgraph Client["Next.js 14 Web Client (Warm Paper UI)"]
        UI["15 App Router Routes<br/>Dashboard • Roadmap • 4 Skills • FSRS • Exams • Analytics"]
        Audio["Web Audio & Speech<br/>getUserMedia + AudioContext AnalyserNode VAD<br/>Browser SpeechRecognition & speechSynthesis"]
    end

    subgraph API["FastAPI Async API (/api/v1)"]
        Sec["Security & Middleware<br/>bcrypt (12) • HS256 JWT (type-checked)<br/>CSRF Origin Check • Sliding-Window Rate Limit"]
        WS["Voice WebSocket Gateway<br/>Origin CSWSH Check • Subprotocol/Cookie Auth<br/>asyncio.Event Safe Barge-in"]
        Engines["Domain Services<br/>FSRS v4.5 DSR • Open Roadmap & Gatekeeper<br/>Dynamic AI Generator (SHA-256 Dedup + Quota)"]
    end

    subgraph Data["Persistence & External AI"]
        DB[("PostgreSQL 16 / Async SQLite<br/>24 ORM Tables • Alembic 0001–0003")]
        Cache[("Redis 7 / In-Memory Fallback<br/>AI Cache • Daily Quota • Rate Limit")]
        Gemini["Google Gemini API<br/>gemini-3.5-flash-lite (x-goog-api-key)"]
    end

    subgraph Unsupported["Explicitly UNSUPPORTED Boundaries"]
        NoLive["No Gemini Live (0 bidiGenerateContent models)<br/>No Acoustic Phoneme/Tone DSP (score: null)<br/>No Server TTS (/api/v1/voice/tts -> HTTP 501)<br/>No Auto Hanzi Stroke-Order Grading"]
    end

    UI -- "REST + HttpOnly Cookies / Bearer" --> Sec
    Audio -- "WS JSON + Interim Transcripts" --> WS
    Sec --> Engines
    WS --> Engines
    Engines --> DB
    Engines --> Cache
    Engines -- "generateContent (Structured JSON)" --> Gemini
    WS -. "Honest Boundary" .-> Unsupported
```

---

## Verified Capabilities Matrix (REAL vs. UNSUPPORTED)

### REAL (Implemented & Verified)

| Module | Verified Scope & Technical Behavior |
| :--- | :--- |
| **Dual-Language Curriculum & Open Roadmap** | **English** (CEFR A1–C2, IELTS Academic, TOEIC L&R) and **Mandarin Chinese** (Pinyin, HSK 3.0 L1–L9 with HSK 2.0 cross-reference, HSKK Basic & Intermediate speaking mocks). **12 courses, 18 playable lessons** across all levels on an **open unlocked roadmap** (zero hard-locked lessons) with `>= 80%` gatekeeper mastery tracking. |
| **Dynamic AI Exercise Generation (4 Skills)** | Powered by `gemini-3.5-flash-lite` (`x-goog-api-key` header) for **Listening, Speaking, Reading, Writing** plus **Gemini Writing Evaluation**. Enforces Pydantic v2 structured output, domain/Hanzi/MCQ answer verification, SHA-256 duplicate prevention, DB persistence in `generated_exercises`, Redis/memory caching, bounded retry, daily per-user quota, and honest HTTP `503`/`429` errors with zero fake fallback. |
| **Cascaded Real-Time Voice Tutor (Online-Only)** | Browser `getUserMedia` + `AudioContext` `AnalyserNode` RMS waveform/VAD -> Browser `SpeechRecognition` (`interimResults=true`, EN/ZH) -> FastAPI WebSocket (Origin CSWSH check, Bearer/subprotocol/cookie auth, `asyncio.Event` safe barge-in cancellation, exponential backoff auto-reconnect) -> Gemini `gemini-3.5-flash-lite` with **Active Memory Injection** from real `LearningMistake` records -> Browser `speechSynthesis` (`onstart`/`onend`/`onerror` lifecycle + barge-in interruption + live p50/p95 & first-audio latency HUD). |
| **FSRS v4.5 & Honest Analytics** | 17-weight DSR algorithm (`R = (1 + t / (9 * S))^-1`), live time-decayed retention (`now - last_reviewed_at`), `LearningMistake` ledger, weak-area recommendations, and honest zero-state Dashboard & Analytics (zero hardcoded fake weekly series, badges, or fallback scores). |
| **Security & Production Hardening** | `bcrypt` (12 rounds), HS256 JWT with `type` separation (`access` vs `refresh`), refresh token rotation & DB revocation (`revoked_tokens`), dev-only `/auth/demo-login`, CSRF `Origin`/`Referer` enforcement for cookie-authenticated mutations (including `/auth/refresh` & `/auth/logout`), `Strict-Transport-Security` outside development, Redis-ready sliding-window rate limiting (`/login`, `/register`, `/refresh`, AI generate, WS connect), `AUTO_FALLBACK_SQLITE` gated to `development`, Alembic migrations `0001`–`0003`, non-root multi-stage Dockerfiles (`appuser` / `node`) + `HEALTHCHECK`, and GitHub Actions CI. |
| **Docker Production Stack (4 Services)** | Verified live with `docker compose up --build -d`: `postgres:16-alpine`, `redis:7-alpine`, `api` (`uid=1000(appuser)`), and `web` (`uid=1000(node)`) all `healthy`, Alembic `0003_widen_cefr_columns (head)` applied on PostgreSQL 16 (`25` tables), `/api/v1/health` reporting PostgreSQL + Redis connected. See [FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md). |

### UNSUPPORTED (Explicitly Disclosed)

| Capability | Current Status & Verified Reason |
| :--- | :--- |
| **Gemini Live Native Bidirectional Audio (`bidiGenerateContent`)** | **UNSUPPORTED.** Live API probe verified `0` `bidiGenerateContent` models available on `v1beta`/`v1alpha` for the active API key; cascaded browser STT + Gemini LLM + browser TTS pipeline is used instead. |
| **Phoneme / Tone-Level Acoustic Pronunciation Scoring** | **UNSUPPORTED.** Returns `overall_score: null`, `tone_accuracy_score: null`, `acoustic_dsp_available: false`, `pronunciation_scoring_status: "UNSUPPORTED"`. Requires a labeled phoneme/tone corpus and forced-alignment/GOP acoustic model. |
| **Server-Side Neural TTS** | **UNSUPPORTED.** `/api/v1/voice/tts` and `/api/tts` return honest HTTP `501 Not Implemented` (`status: "experimental_stub"`) with zero unofficial Google Translate scraping. |
| **Automated Hanzi Stroke-Order Verification** | **UNSUPPORTED.** The Writing canvas currently counts user strokes and displays reference guides (`stroke_order_guide`) rather than grading directional stroke sequence. |
| **Offline AI / Offline Voice Tutor** | **UNSUPPORTED.** Requires online browser speech services and Gemini API connectivity. |
| **IELTS General Training & TOEIC Writing** | **UNSUPPORTED.** Exam center supports IELTS Academic, TOEIC L&R, HSK 3.0 / 2.0, and HSKK mocks only. |

---

## Real Verified Benchmarks & Test Results

All measurements below were recorded directly against live `gemini-3.5-flash-lite` calls and the project's automated test suites—no estimates or extrapolated numbers.

### 1. Dynamic AI Exercise Generation (`gemini-3.5-flash-lite`, HTTP 200)

| Skill & Language | End-to-End Latency | Prompt Tokens | Completion Tokens | Total Tokens |
| :--- | :---: | :---: | :---: | :---: |
| **Listening (EN)** | `5190.6 ms` | `341` | `1407` | `1748` |
| **Speaking (ZH)** | `3109.0 ms` | `330` | `824` | `1154` |
| **Reading (EN)** | `3815.9 ms` | `282` | `1293` | `1575` |
| **Writing (ZH)** | `2613.0 ms` | `265` | `486` | `751` |

### 2. Cascaded Voice Tutor Turn Latency (`n=6` live turns: 3 EN + 3 ZH)

| Metric | Measured Value | Notes |
| :--- | :---: | :--- |
| **LLM Latency (p50 / p95)** | `2054.3 ms` / `2633.6 ms` | Live `gemini-3.5-flash-lite` structured turn |
| **Server Total Latency (p50 / p95)** | `2060.3 ms` / `2639.7 ms` | ~`6 ms` FastAPI + DB/mistake-ledger overhead |
| **Tokens per Turn** | `1133.7` avg (`977`–`1274`) | Includes Active Mistake Memory + 6-turn window |
| **Pronunciation Scoring Status** | `UNSUPPORTED` (6/6 turns) | Grammar & semantic coaching layers active |

### 3. Automated Verification Matrix

| Check | Command | Verified Result |
| :--- | :--- | :--- |
| **Backend Offline Suite (`pytest`)** | `cd apps/api && pytest -m "not live_gemini" -q` | **`41 passed`** (deterministic offline with `GEMINI_API_KEY=""`, isolated `:memory:` DB, 0 live calls) |
| **Backend Live Gemini Integration** | `RUN_LIVE_GEMINI_TESTS=1 pytest -m live_gemini -v` | **`4 passed`** (strictly quota-capped at 5 live `gemini-3.5-flash-lite` requests) |
| **Backend Master E2E Script** | `cd apps/api && python -m tests.run_all_e2e` | **`46/46 checks passed`** (offline deterministic in CI, Phases 1–6) |
| **Frontend Typecheck & Production Build** | `cd apps/web && npx tsc --noEmit && npm run build` | **`0` TypeScript errors**, **`15/15` routes** built |
| **Playwright Browser E2E (Docker Stack)** | `DOCKER_ACCEPTANCE=1 E2E_BASE_URL=http://localhost:13000 npx playwright test` | **`11 passed, 3 skipped`** (viewport filters), **`0 failed`** on live Postgres 16 + Redis 7 + non-root API/Web containers (`linguaai_dev.db` SHA-256 untouched) |
| **Alembic Migration Round-Trip** | `alembic upgrade head -> downgrade -1 -> upgrade head` | **PASS** on live PostgreSQL 16 (`0003_widen_cefr_columns (head)`) and isolated SQLite |
| **Docker Compose Full Runtime** | `docker compose up --build -d` + `/api/v1/health` | **PASS** (4/4 containers `healthy`, non-root `uid=1000`, Postgres + Redis live). Full evidence in [FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md). |

---

## Visual Walkthrough (Playwright Verified Captures)

Captured during Playwright E2E execution across desktop (`1440x900`) and mobile (`390x844`) viewports:

| Dashboard (Honest Zero-State & Radar) | Open Learning Roadmap (EN / ZH) |
| :---: | :---: |
| ![Dashboard Desktop](docs/screenshots/dashboard-desktop.png) | ![Roadmap Desktop](docs/screenshots/roadmap-desktop.png) |
| **Dynamic AI Reading Lab** | **Voice Studio (Cascaded Pipeline & Disclosure)** |
| ![Reading Desktop](docs/screenshots/reading-desktop.png) | ![Voice Studio Desktop](docs/screenshots/voice-studio-desktop.png) |
| **Adaptive Analytics & Mistake Ledger** | **Responsive Mobile Drawer (`390x844`)** |
| ![Analytics Desktop](docs/screenshots/analytics-desktop.png) | ![Mobile Drawer](docs/screenshots/mobile-drawer.png) |

---

## Quickstart & Testing

### 1. Environment Setup

```bash
cp .env.example .env
# Set GEMINI_API_KEY for live dynamic exercise generation and Voice Tutor turns.
# For non-development environments (APP_ENV != development), set a >= 32-char JWT_SECRET_KEY.
```

### 2. Local Development (Backend & Frontend)

**Backend (`apps/api`):**
```bash
cd apps/api
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend (`apps/web`):**
```bash
cd apps/web
npm ci
npm run dev
```

*(On Windows, [`start.bat`](./start.bat) launches both services, [`stop.bat`](./stop.bat) stops them, and [`verify_all.bat`](./verify_all.bat) runs backend E2E + TypeScript checks. In `APP_ENV=development`, `ensure_database_seeded()` provisions the local dev account `learner@lingua.ai` / `LinguaAI@2026`.)*

### 3. Docker Compose (Production-Oriented Config)

```bash
# Requires Docker Engine running and strong POSTGRES_PASSWORD + JWT_SECRET_KEY in .env
docker compose config -q
docker compose up --build
```

### 4. Running Verification Suites

```bash
# Backend pytest suite (isolated sqlite+aiosqlite:///:memory:)
cd apps/api
pytest -v
python -m tests.run_all_e2e

# Frontend typecheck, build, and Playwright E2E
cd apps/web
npx tsc --noEmit
npm run build
npx playwright test
```

---

## Further Reading

- **[`CASE_STUDY.md`](./CASE_STUDY.md)** — Deep technical write-up on open roadmap consistency, FSRS v4.5 retention decay, Gemini structured generation & SHA-256 deduplication, the SQLAlchemy pool cancellation fix during WebSocket barge-in, security hardening, and exact limitations.
- **[`ARCHITECTURE_AND_WORKLOG.md`](./ARCHITECTURE_AND_WORKLOG.md)** — Synchronized system architecture (24 ORM tables, AI adapter interfaces, directory tree) and Phases 0–6 engineering worklog.
- **[`README.vi.md`](./README.vi.md)** — Vietnamese edition of this portfolio README.
