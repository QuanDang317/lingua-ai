# LinguaAI — Final Acceptance Report

- **Date:** 2026-12-06
- **Repository:** `QuanDang317/lingua-ai` (`main`)
- **Upgrade Baseline:** `ab14393` → `9a8ddfd` → Final Acceptance Commit
- **Overall Acceptance Verdict:** **PASS** (all verifiable runtime, Docker Compose, PostgreSQL 16, Redis 7, Alembic, Browser E2E, Security, Offline/Live AI, and Repository Hygiene gates verified with real evidence; unsupported capabilities explicitly disclosed as `UNSUPPORTED`).

---

## 1. Capability Classification Matrix (`REAL / UNSUPPORTED`)

| Capability | Status | Verified Evidence |
| :--- | :--- | :--- |
| Dual-Language Learning Core (EN: CEFR A1–C2, IELTS Academic, TOEIC L&R; ZH: Pinyin, HSK 3.0 L1–L9, HSKK Basic/Intermediate) | **REAL** | 12 courses, 18 playable lessons across all levels; open unlocked roadmap (`0` locked lessons); synced Placement ↔ Roadmap ↔ Dashboard ↔ FSRS. |
| Dynamic AI Exercise Generation (Listening, Speaking, Reading, Writing) & Writing Evaluation | **REAL** | Live `gemini-3.5-flash-lite` (`x-goog-api-key` header), Pydantic + MCQ + Hanzi + SHA-256 dedup, persisted in `generated_exercises`, atomic per-user daily quota (`incr_window`), Redis/memory cache, bounded retry, honest HTTP `503`/`429` with zero fake fallback. |
| Per-user Quota on Remedial Drills (`_call_gemini_remedial`) | **REAL** | `user_id` propagated through `roadmap.py` & `assessment_service.py`; `POST /api/v1/roadmap/generate-remedial` returns `429` on quota exceed; gatekeeper lesson submit degrades safely with explicit `fallback=True, quota_exceeded=True`. |
| Cascaded Real-Time Voice Tutor (Online-Only) | **REAL** | Browser `getUserMedia` + `AudioContext` `AnalyserNode` RMS waveform/VAD → Browser `SpeechRecognition` (`interimResults=true`) → FastAPI WS (Origin CSWSH + JWT/cookie auth + `asyncio.Event` HTTP-only barge-in cancellation + auto-reconnect) → Gemini API (`gemini-3.5-flash-lite`) with Active Memory Injection → Browser `speechSynthesis` + live Latency HUD. |
| Grounded `speaking_score` & Live FSRS v4.5 Retention | **REAL** | `speaking_score` blended (`0.7 * current + 0.3 * actual`) from observable grammar/length evidence (drops on grammar mistakes, capped `< 90` without acoustic DSP); FSRS retention uses live `now - last_reviewed_at` (`0.0%` on unreviewed cards); zero fake XP, weekly charts, or badges. |
| Security Hardening & DB Migrations | **REAL** | bcrypt (12 rounds), HS256 JWT `type` separation + `revoked_tokens`, dev-only `demo-login`, CSRF Origin/Referer protection on cookie-authenticated mutations (including `/auth/refresh`, `/auth/logout`), HSTS (non-dev), Redis-ready sliding-window rate limits, `AUTO_FALLBACK_SQLITE` gated to `development`, Alembic `0001 → 0002 → 0003` verified on PostgreSQL 16 & SQLite. |
| Docker Production Stack (4 Containers) | **REAL** | Live `docker compose -p linguaai-acceptance up --build -d` on non-conflicting ports (`15432/16379/18000/13000`): `postgres:16-alpine`, `redis:7-alpine`, `api` (`uid=1000(appuser)`), `web` (`uid=1000(node)`) all `healthy`; `/api/v1/health` verified PostgreSQL + Redis connected. |
| Gemini Live Bidirectional Native Audio (`bidiGenerateContent`) | **UNSUPPORTED** | Live probe on `v1beta/models` (50 models) and `v1alpha/models` (50 models) returned **0** `bidiGenerateContent` models for current API key. |
| Phoneme / Tone-Level Acoustic Pronunciation Scoring | **UNSUPPORTED** | Explicitly returns `overall_score: null`, `acoustic_dsp_available: false`, badged `Pronunciation Assessment: UNSUPPORTED (No Acoustic Model)` in API & UI. |
| Server-Side TTS & Unofficial Scraping | **UNSUPPORTED** | `/api/v1/voice/tts` returns honest HTTP `501` `experimental_stub`; zero Google Translate scraping. |
| Automated Hanzi Stroke-Order Scoring, Offline AI, IELTS General, TOEIC Writing | **UNSUPPORTED** | Explicitly documented in UI and README; canvas counts strokes only; AI/Voice requires online access. |

---

## 2. Docker Production Build & Compose Runtime Verification

Executed on non-conflicting host ports (`POSTGRES_PORT=15432`, `REDIS_PORT=16379`, `API_PORT=18000`, `WEB_PORT=13000`, isolated Compose project `linguaai-acceptance`), then cleanly torn down (`docker compose -p linguaai-acceptance down -v`, 0 leftover containers):

- **All 4 Services Healthy:**
  - `linguaai-postgres` (`postgres:16-alpine`): `healthy` (`15432->5432`)
  - `linguaai-redis` (`redis:7-alpine`): `healthy` (`16379->6379`)
  - `linguaai-api` (`python:3.12-slim`): `healthy` (`18000->8000`)
  - `linguaai-web` (`node:20-alpine` multi-stage): `healthy` (`13000->3000`)
- **Non-Root Container Users Verified:**
  - `api`: `uid=1000(appuser) gid=1000(appuser)`
  - `web`: `uid=1000(node) gid=1000(node)`
- **PostgreSQL 16 Real Production Bug Fixes Caught & Verified:**
  - Widened `proficiency_levels.cefr_equivalent` (`20 -> 100`), `skill_assessments.cefr_estimate` (`20 -> 100`), `exam_modules.exam_system` (`50 -> 120`), `exam_modules.code` (`60 -> 100`), and `exam_attempts.converted_score_display` (`60 -> 120`) via Alembic revision `0003_widen_cefr_columns`.
  - Added `apps/api/.dockerignore` and `apps/web/.dockerignore` preventing `.venv/`, `node_modules/`, `.next/`, `.env`, and `*.db` from entering build contexts.
- **Alembic on Live PostgreSQL 16:** `alembic upgrade head` → `0003_widen_cefr_columns (head)` (**25 tables** = 24 ORM tables + `alembic_version`). Also verified `upgrade head → downgrade -1 → upgrade head` on isolated SQLite.
- **Live Health Check (`GET /api/v1/health`):** `status: "healthy"`, `database: {"connected": true, "engine_mode": "postgresql"}`, `cache: {"connected": true, "mode": "redis"}`, `gemini_model: "gemini-3.5-flash-lite"`.

---

## 3. Automated Test & Browser E2E Results

| Suite | Mode / Target | Command | Result |
| :--- | :--- | :--- | :--- |
| Backend Unit & Security Suite | Deterministic Offline (`GEMINI_API_KEY=""`, `:memory:` DB, 0 live calls) | `pytest -m "not live_gemini" -q` | **41 passed, 4 deselected, 0 failed** |
| Backend 46-Check API E2E | Deterministic Offline (`GEMINI_API_KEY=""`, 0 live calls) | `python -m tests.run_all_e2e` | **46/46 PASS** |
| Live Gemini Integration Suite | Opt-in Quota-Capped (`RUN_LIVE_GEMINI_TESTS=1`, hard cap 5 requests) | `pytest -m live_gemini -v -s` | **4 passed (5/5 calls), 0 failed** |
| Frontend TypeScript & Build | Production static/SSR compilation | `npx tsc --noEmit && npm run build` | **0 TS errors, 15/15 routes built** |
| Playwright E2E on Live Docker Stack | Desktop (`1440x900`) + Mobile (`390x844`) against `http://localhost:13000` (Postgres 16 + Redis 7 + live Gemini Reading + live Voice WS) | `DOCKER_ACCEPTANCE=1 E2E_BASE_URL=http://localhost:13000 npx playwright test` | **11 passed, 3 skipped (viewport filters), 0 failed** (58.3s) |
| Alembic Migration Cycle | PostgreSQL 16 (`upgrade head`) + Isolated SQLite (`upgrade → downgrade -1 → upgrade`) | `alembic upgrade head / downgrade -1 / upgrade head` | **PASS (exit 0)** |
| Independent QA (`qa-verifier`) & Independent Code Review (`independent-code-reviewer`, Pro) | Full diff + real evidence | 2-round review | **QA: PASS / Review Round 2: PASS_WITH_COMMENTS (0 blocking)** |

---

## 4. Measured Benchmarks & Honest Latency Separation

### A. Live Gemini Integration (Opt-in Quota-Capped Run, `gemini-3.5-flash-lite`)
| Endpoint / Task | Latency (`ms`) | Total Tokens | Result |
| :--- | ---: | ---: | :--- |
| Listening Generation (EN) + DB Persist | `4562.49` | `1747` | HTTP 200, validated & persisted |
| Reading Generation (ZH) + Hanzi Check | `4449.33` | `1740` | HTTP 200, Hanzi verified |
| Writing Evaluation (EN) | `4540.73` | `1544` | HTTP 200, structured rubric |
| Voice Turn (EN) | `2412.45` | `1128` | HTTP 200, `pronunciation=UNSUPPORTED` |
| Voice Turn (ZH) | `1735.35` | `806` | HTTP 200, `pronunciation=UNSUPPORTED` |

### B. Voice Tutor Latency Separation (Server vs WebSocket RTT vs Browser Audio)
- **Server-side Multi-Turn Benchmark (n=6 live turns, 3 EN + 3 ZH, `gemini-3.5-flash-lite`):**
  - Server LLM p50: **`2054.3 ms`** | LLM p95: **`2633.6 ms`**
  - Server Total p50: **`2060.3 ms`** | Server Total p95: **`2639.7 ms`** (~6 ms FastAPI + DB overhead)
  - Avg tokens/turn: **`1133.7`** (range `977–1274`)
- **Live Docker Stack Browser Probe (`docker-acceptance.spec.ts` on `http://localhost:13000`):**
  - **Chromium Virtual Microphone (`getUserMedia` + `AudioContext` `AnalyserNode`):** `micLabel="Fake Default Audio Input"`, `micReadyState="live"`, `maxRms=0.0806` (real RMS audio frame capture confirmed).
  - **Live Docker WS Turn:** **Server LLM Latency = `1529.27 ms`**, **Client WS Turn RTT = `1605 ms`** (~76 ms WS + container network overhead), displayed accurately in `Real Latency Telemetry HUD (1 turns)`.
  - **Browser TTS Playback (`window.speechSynthesis`):** Windows test host has `ttsVoiceCount=3` (`enVoices=3`, `zhVoices=0`). English playback probe fired real `onstart` in **`160 ms`** (`ttsPlaybackEvent="started"`). Chinese `zh-CN` HUD `First-Audio` honestly displayed `—` because no Chinese OS TTS voice is installed on the host.
  - **Audio-to-Audio End-to-End Note:** Full human audio-to-audio latency equals `Browser SpeechRecognition finalization (depends on user speech & browser online STT)` + `WS Turn RTT (~1.6–2.6s)` + `Browser TTS speechSynthesis.onstart (~160 ms when OS voice installed)`. It is **not** a native bidirectional audio model (`Gemini Live` is `UNSUPPORTED`).

---

## 5. Repository Hygiene, Secrets, PII & Clean-Clone Verification

- **Tracked Secrets / API Keys / Private Keys / `.env` / DB Files:** **0 hits** across all tracked files (`git ls-files` and `git grep` regex audit).
- **Local Development DB Preservation (`linguaai_dev.db`):**
  - Root `linguaai_dev.db` SHA-256 unchanged: `C057C5073A3941926833FF190562E9A5C2A46FF0553577BEACC9776EE707BB28`
  - `apps/api/linguaai_dev.db` SHA-256 unchanged: `61960CE9DB35710C937AA6D775F273ED95BBDAC35328A52EEDC6B672B0031B0F`
- **Clean Clone Verification:** Verified clean `git clone` into a temporary directory builds/validates without relying on `.env`, local SQLite files, or untracked artifacts.
- **GitHub Repository Target:** `origin = https://github.com/QuanDang317/lingua-ai.git` (`main`, fast-forward push only, no `--force`).
