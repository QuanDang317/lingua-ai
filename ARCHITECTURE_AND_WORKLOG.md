# LINGUAAI – KIẾN TRÚC HỆ THỐNG, THIẾT KẾ KỸ THUẬT & NHẬT KÝ LÀM VIỆC (ENGINEERING WORKLOG)

> **Dự án:** LinguaAI – Bilingual Adaptive Language Learning & Cascaded AI Voice Tutor Platform  
> **Ngôn ngữ mục tiêu:** Tiếng Anh (CEFR A1–C2, TOEIC L&R, IELTS Academic) & Tiếng Trung Phổ thông (Pinyin & Biến điệu, HSK 3.0 Cấp 1–9 đối chiếu HSK 2.0 Cấp 1–6, HSKK Sơ & Trung cấp)  
> **Trạng thái tài liệu:** Đồng bộ 100% với mã nguồn hiện tại sau Phase 6 (`README.md`, `README.vi.md`, `CASE_STUDY.md`).

---

## MỤC LỤC
1. [Nhật ký Làm việc & Theo dõi Tiến độ (Phases 0–6)](#1-nhật-ký-làm-việc--theo-dõi-tiến-độ-phases-06)
2. [Nguyên tắc Kỹ thuật & Ranh giới Trung thực](#2-nguyên-tắc-kỹ-thuật--ranh-giới-trung-thực)
3. [Kiến trúc Tổng thể Hệ thống (System Architecture)](#3-kiến-trúc-tổng-thể-hệ-thống-system-architecture)
4. [Kiến trúc Cascaded Voice Tutor & Dual-Path Processing](#4-kiến-trúc-cascaded-voice-tutor--dual-path-processing)
5. [Thiết kế AI Layer & Dynamic Exercise Generator](#5-thiết-kế-ai-layer--dynamic-exercise-generator)
6. [Cấu trúc Thư mục Monorepo Thực tế](#6-cấu-trúc-thư-mục-monorepo-thực-tế)
7. [Cơ sở dữ liệu Hybrid (24 Bảng ORM + Alembic 0001–0002)](#7-cơ-sở-dữ-liệu-hybrid-24-bảng-orm--alembic-00010002)
8. [Tổng hợp Kết quả Kiểm thử & Đo đạc Thực tế](#8-tổng-hợp-kết-quả-kiểm-thử--đo-đạc-thực-tế)

---

## 1. NHẬT KÝ LÀM VIỆC & THEO DÕI TIẾN ĐỘ (PHASES 0–6)

| Phase | Tên Giai đoạn | Trạng thái | Tiến độ | Ghi chú Nghiệm thu Thực tế |
| :---: | :--- | :---: | :---: | :--- |
| **Phase 0** | **System Architecture & Blueprint** | ✅ Hoàn thành | 100% | Hoàn tất kiến trúc monorepo, schema quan hệ + JSONB, đặc tả API và hợp đồng dữ liệu song ngữ EN/ZH. |
| **Phase 1** | **Foundation, Hybrid DB & Open Roadmap** | ✅ Hoàn thành | 100% | 24 bảng ORM SQLAlchemy 2.0 (`0001`–`0002`), Seeder EN/ZH (**12 khóa học, 18 bài học** trên **lộ trình mở không khóa cứng**), Gatekeeper `>= 80%`, Next.js Warm Paper UI. |
| **Phase 2** | **Cascaded AI Voice Tutor & Mistake Memory** | ✅ Hoàn thành | 100% | WebSocket Gateway (`/api/v1/voice/ws/{conversation_id}`), `getUserMedia` + `AudioContext` `AnalyserNode` VAD + Browser `SpeechRecognition` / `speechSynthesis`, `asyncio.Event` barge-in an toàn, Active Memory Injection từ `learning_mistakes`, công bố rõ `UNSUPPORTED` cho phát âm âm học. |
| **Phase 3** | **Four Skills Modules, Dynamic AI & FSRS v4.5** | ✅ Hoàn thành | 100% | Listening, Reading (tách từ ghép & tra cứu), Writing (Gemini Writing Evaluation & bảng đếm nét Hanzi), Dynamic AI Generator (`gemini-3.5-flash-lite`, SHA-256 dedup, DB persistence), FSRS v4.5 DSR 17 trọng số kèm suy giảm trí nhớ theo thời gian thực. |
| **Phase 4** | **Adaptive Personalization & Honest Analytics** | ✅ Hoàn thành | 100% | Radar 6 kỹ năng, Placement Test, sổ cái `learning_mistakes`, Remediation Drills, trạng thái rỗng trung thực trên Dashboard & Analytics (không số liệu giả). |
| **Phase 5** | **Exam Preparation Center** | ✅ Hoàn thành | 100% | Phòng thi bấm giờ cho **IELTS Academic** (`1.0–9.0`), **TOEIC L&R** (`10–990`), **HSK 3.0** (`L1–L9` đối chiếu **HSK 2.0** `L1–L6`) và **HSKK Sơ & Trung cấp**. *(IELTS General Training & TOEIC Writing không thuộc phạm vi triển khai.)* |
| **Phase 6** | **Security Hardening, Testing & Portfolio Docs** | ✅ Hoàn thành | 100% | bcrypt (12), JWT tách `access`/`refresh` + `revoked_tokens`, CSRF `Origin`/`Referer`, CSWSH check, rate limiting, `pytest` (`39 passed`), E2E (`46/46`), Playwright (`9 passed, 1 skipped, 0 failed`), CI & Portfolio Docs. *(Docker runtime smoke test bị chặn cục bộ do Docker Desktop daemon chưa bật.)* |

---

## 2. NGUYÊN TẮC KỸ THUẬT & RANH GIỚI TRUNG THỰC

1. **Zero Fake Data / Zero Silent Mock Fallbacks:**
   - Dashboard & Analytics mới tạo hiển thị trạng thái rỗng trung thực (`"Chưa có điểm đánh giá"`), không hardcode chuỗi tuần giả hay điểm fallback.
   - Khi thiếu `GEMINI_API_KEY`, hết quota ngày (`GEMINI_DAILY_QUOTA_PER_USER`) hoặc Gemini API lỗi, hệ thống trả lỗi trung thực HTTP `503` / `429` / `502` và hiển thị rõ qua `ErrorBanner`.
2. **Explicit `UNSUPPORTED` Boundaries:**
   - **Gemini Live (`bidiGenerateContent`):** API key hiện tại có `0` model hỗ trợ `bidiGenerateContent` trên `v1beta`/`v1alpha` $\rightarrow$ sử dụng pipeline cascaded trực tuyến.
   - **Chấm điểm Phát âm / Thanh điệu Âm học (Phoneme/Tone DSP):** Chưa tích hợp mô hình GOP/forced-alignment $\rightarrow$ trả về `overall_score: null`, `tone_accuracy_score: null`, `acoustic_dsp_available: false`, `pronunciation_scoring_status: "UNSUPPORTED"`.
   - **Server-Side Neural TTS:** `/api/v1/voice/tts` và `/api/tts` trả về HTTP `501 Not Implemented` (`experimental_stub`); âm thanh phía client dùng Browser `window.speechSynthesis`.
   - **Chấm Thứ tự Nét Chữ Hán Tự động:** Canvas luyện viết hiện đếm số nét người dùng vẽ và hiển thị hướng dẫn tham khảo (`stroke_order_guide`), chưa chấm tự động hướng nét.
3. **Open Unlocked Curriculum + Gatekeeper Mastery:**
   - Toàn bộ 18 bài học trong 12 khóa học đều mở sẵn (`status = "unlocked"`) để người học trung cấp/nâng cao truy cập trực tiếp.
   - Điểm chuẩn `>= 80%` tại bài đánh giá dùng để ghi nhận hoàn thành (`completed`), cập nhật tiến độ và sinh bài ôn bù cho các `skill_tags` sai.

---

## 3. KIẾN TRÚC TỔNG THỂ HỆ THỐNG (SYSTEM ARCHITECTURE)

```mermaid
flowchart TB
    subgraph Client["Frontend (apps/web — Next.js 14 App Router, TypeScript, Warm Paper UI)"]
        UI_Dash["Dashboard & Analytics<br/>(Honest Zero-State, 6-Axis SVG Radar)"]
        UI_Road["Open Learning Roadmap & Lesson Player<br/>(12 Courses, 18 Lessons, Gatekeeper >= 80%)"]
        UI_Voice["Speaking Studio (Online-Only Cascaded)<br/>(getUserMedia + AudioContext AnalyserNode + Web Speech STT/TTS)"]
        UI_Skills["4 Skills Labs & FSRS v4.5<br/>(Dynamic Gemini Exercises, Hanzi Stroke Counter, FSRS Deck)"]
        UI_Exam["Exam Center<br/>(IELTS Academic, TOEIC L&R, HSK 3.0 / 2.0, HSKK)"]
    end

    subgraph Gateway["Backend API (apps/api — FastAPI Async, Python 3.12)"]
        Sec["Security & Middleware<br/>(bcrypt 12, HS256 JWT, CSRF Origin, Sliding-Window Rate Limit)"]
        REST["REST v1 Routers<br/>(Auth, Dashboard, Roadmap, Lessons, Skills, Adaptive, Exams, Voice)"]
        WS["Voice WebSocket Gateway<br/>(Origin CSWSH Check, Subprotocol/Cookie Auth, asyncio.Event Barge-in)"]
        Services["Domain Services<br/>(FSRS v4.5, Dynamic Exercise Generator, Mistake Ledger, Remediation)"]
    end

    subgraph AI_Layer["AI & Persistence"]
        Gemini["Google Gemini API<br/>(gemini-3.5-flash-lite, x-goog-api-key, Pydantic v2 Validation)"]
        DB[("PostgreSQL 16 (Prod) / Async SQLite (Dev)<br/>24 ORM Tables + Alembic 0001–0002")]
        RD[("Redis 7 / In-Memory Fallback<br/>(AI Response Cache, Daily Quota, Rate Limiter)")]
    end

    UI_Dash & UI_Road & UI_Skills & UI_Exam <-->|"REST JSON (HttpOnly Cookies / Bearer)"| Sec
    Sec --> REST
    UI_Voice <-->|"WS JSON (Transcripts, Barge-in, Latency Telemetry)"| WS
    REST & WS --> Services
    Services --> Gemini
    Services --> DB
    Services --> RD
```

---

## 4. KIẾN TRÚC CASCADED VOICE TUTOR & DUAL-PATH PROCESSING

Luồng xử lý tại [`apps/api/app/api/v1/voice.py`](./apps/api/app/api/v1/voice.py), [`apps/api/app/services/voice_service.py`](./apps/api/app/services/voice_service.py) và [`apps/web/src/app/(app)/speaking/page.tsx`](./apps/web/src/app/(app)/speaking/page.tsx):

1. **Client Audio & STT (Online-Only):**
   - `navigator.mediaDevices.getUserMedia` + `AudioContext` `AnalyserNode` tính mức RMS thời gian thực cho waveform và phát hiện giọng nói (`SPEECH_RMS_THRESHOLD = 0.025`).
   - Browser `SpeechRecognition` (`interimResults = true`) chuyển giọng nói thành văn bản EN/ZH và gửi qua WebSocket kèm `client_sent_at_ms`.
2. **WebSocket Gateway & Barge-in An toàn:**
   - Kiểm tra `Origin` (chống CSWSH), chặn JWT trên query string (`?token=`), xác thực token `type == "access"` qua `Authorization` / `Sec-WebSocket-Protocol` / HttpOnly cookie và kiểm tra quyền sở hữu `AIConversation.user_id` **trước khi** `websocket.accept()`.
   - Trước khi gọi Gemini API, `process_voice_turn()` gọi `await db.rollback()` để giải phóng transaction DB; lệnh gọi Gemini được bọc bằng `asyncio.wait(..., FIRST_COMPLETED)` với `cancel_event`. Khi người dùng ngắt lời (`client.barge_in`), chỉ task HTTP Gemini bị hủy mà không ảnh hưởng connection pool SQLAlchemy.
3. **Dual-Path & Active Memory Injection:**
   - **Path A (Gemini LLM):** Bơm tối đa 3 lỗi chưa thuần thục (`mastery_score < 0.8`) từ `learning_mistakes` + 6 lượt hội thoại gần nhất vào `gemini-3.5-flash-lite` để trả lời theo kỹ thuật *Implicit Recasting*, kèm lớp sửa ngữ pháp (`GrammarCorrectionLayer`) và gợi ý diễn đạt tự nhiên (`SemanticFeedbackLayer`).
   - **Path B (Deterministic Text Heuristic):** Kiểm tra các mẫu lỗi văn bản/trật tự từ/lượng từ xác định và cập nhật `learning_mistakes`. Lớp chấm phát âm âm học trả trạng thái `UNSUPPORTED` (`overall_score: null`).
4. **Client Playback & Telemetry HUD:**
   - Browser `speechSynthesis` đọc phản hồi AI, quản lý vòng đời `onstart`/`onend`/`onerror`, ngắt tức thì khi người dùng nói đè, và hiển thị HUD đo độ trễ p50/p95 cùng thời gian tới âm thanh đầu tiên.

---

## 5. THIẾT KẾ AI LAYER & DYNAMIC EXERCISE GENERATOR

| Thành phần | File Triển khai | Vai trò Thực tế |
| :--- | :--- | :--- |
| **Gemini Client** | `apps/api/app/ai/gemini_client.py` | Gọi `v1beta/models/gemini-3.5-flash-lite:generateContent` (`x-goog-api-key`), `responseMimeType: "application/json"`, bounded exponential retry (`0.5s`, `1.2s`), daily per-user quota (`GEMINI_DAILY_QUOTA_PER_USER`), trả lỗi `503`/`429`/`502` minh bạch. |
| **LLM Provider & Factory** | `apps/api/app/ai/factory.py`, `llm_providers.py` | Điều phối `LLMProvider` (`gemini`, `openai`, `adaptive_local`) và `PronunciationProvider` (`text_heuristic_practice` / `experimental_stub` trả `UNSUPPORTED`). |
| **Dynamic Exercise Generator** | `apps/api/app/services/exercise_generator_service.py`, `listening_generator_service.py`, `speaking_generator_service.py` | Sinh mới bài Listening, Speaking Scenario, Reading, Writing và chấm Writing bằng Gemini. Kiểm tra schema Pydantic v2, kiểm tra tỉ lệ ký tự EN/Hanzi, xác minh đáp án MCQ nằm trong `options`, chống trùng lặp bằng SHA-256 (`_compute_content_hash`) và lưu vào `generated_exercises`. |

---

## 6. CẤU TRÚC THƯ MỤC MONOREPO THỰC TẾ

```text
.
├── README.md                              # Portfolio README (English)
├── README.vi.md                           # Portfolio README (Tiếng Việt)
├── CASE_STUDY.md                          # Engineering Case Study (Benchmarks & Trade-offs)
├── ARCHITECTURE_AND_WORKLOG.md            # Tài liệu kiến trúc & worklog (File hiện tại)
├── docker-compose.yml                     # PostgreSQL 16, Redis 7, API, Web (with healthchecks)
├── .github/workflows/ci.yml               # GitHub Actions CI (pytest, tsc, next build, compose check)
├── docs/screenshots/                      # 6 ảnh chụp thực tế từ Playwright E2E
├── worklogs/                              # Nhật ký chi tiết từng Phase (1–6)
├── apps/
│   ├── api/                               # BACKEND (FastAPI Async, Python 3.12, SQLAlchemy 2.0)
│   │   ├── Dockerfile                     # Non-root (appuser) + HEALTHCHECK
│   │   ├── requirements.txt
│   │   ├── alembic/versions/
│   │   │   ├── 0001_initial_linguaai_schema.py
│   │   │   └── 0002_add_generated_exercises.py
│   │   ├── app/
│   │   │   ├── main.py                    # FastAPI app, CORS, CSRF Origin check, Security headers
│   │   │   ├── core/                      # config.py, database.py, redis.py, security.py
│   │   │   ├── ai/                        # gemini_client.py, factory.py, interfaces/, providers/
│   │   │   ├── models/                    # 24 bảng ORM (user, curriculum, progress, vocabulary, voice, exam, generated_exercise)
│   │   │   ├── schemas/                   # Pydantic v2 schemas
│   │   │   ├── services/                  # auth, dashboard, roadmap, assessment, fsrs, skills, adaptive, exams, voice, exercise_generator
│   │   │   ├── api/v1/                    # auth, users, dashboard, roadmap, lessons, skills, adaptive, exams, voice, router
│   │   │   └── seeds/                     # run_seed.py, seed_english.py, seed_chinese.py
│   │   └── tests/                         # pytest suites + run_all_e2e.py (isolated :memory: DB)
│   └── web/                               # FRONTEND (Next.js 14.2.16 App Router, TypeScript, Tailwind)
│       ├── Dockerfile                     # Multi-stage non-root (node) + HEALTHCHECK
│       ├── e2e/core-learning.spec.ts      # Playwright E2E suite (desktop + mobile)
│       └── src/
│           ├── app/
│           │   ├── (auth)/login/page.tsx
│           │   ├── api/tts/route.ts       # Honest HTTP 501 experimental_stub
│           │   └── (app)/                 # page.tsx, roadmap, lessons/[id], speaking, listening, reading, writing, vocabulary, dictionary, exams, analytics
│           ├── components/                # ErrorBanner, GenerationMetaBadge, IpaBadge, skill-radar-chart, sidebar, topbar, settings-modal
│           ├── context/app-context.tsx
│           ├── lib/                       # api.ts, utils.ts
│           └── types/index.ts
```

---

## 7. CƠ SỞ DỮ LIỆU HYBRID (24 BẢNG ORM + ALEMBIC 0001–0002)

Hệ thống sử dụng **24 bảng SQLAlchemy 2.0** (kiểm chứng trực tiếp qua `Base.metadata.tables`), tương thích cả PostgreSQL (`JSONB`) và Async SQLite (`JSON`):

| Nhóm Phân hệ | Các bảng ORM (`24 bảng`) | Vai trò Chính |
| :--- | :--- | :--- |
| **User, Auth & Security (4)** | `languages`, `users`, `user_profiles`, `revoked_tokens` | Tài khoản, hồ sơ ngôn ngữ/mục tiêu, thu hồi JWT refresh token theo `jti`. |
| **Curriculum & Lessons (7)** | `learning_paths`, `proficiency_levels`, `courses`, `lessons`, `lesson_contents`, `exercises`, `exercise_questions` | Giáo trình EN (CEFR A1–C2) & ZH (Pinyin, HSK 3.0 L1–L9 đối chiếu HSK 2.0 L1–L6): 12 khóa học, 18 bài học. |
| **Progress & Mistake Memory (4)** | `learning_progress`, `exercise_attempts`, `skill_assessments`, `learning_mistakes` | Trạng thái bài học mở (`unlocked`/`completed`/`needs_remediation`), điểm 6 trục, sổ cái lỗi sai. |
| **FSRS v4.5 Vocabulary (3)** | `vocabulary`, `user_vocabulary`, `vocabulary_reviews` | Kho từ vựng IPA/Pinyin/Hán-Việt và lịch ôn FSRS 17 trọng số (`stability`, `difficulty`, `due_at`). |
| **Voice Tutor (2)** | `ai_conversations`, `conversation_messages` | Phiên hội thoại cascaded, danh sách lỗi đã bơm (`injected_mistake_ids`), báo cáo cuối phiên. |
| **Exam Center (3)** | `exam_modules`, `mock_tests`, `exam_attempts` | Đề thi & lịch sử làm bài IELTS Academic, TOEIC L&R, HSK 3.0 / 2.0, HSKK. |
| **Dynamic AI Persistence (1)** | `generated_exercises` *(Alembic `0002`)* | Lưu bài tập AI động kèm `content_hash` (SHA-256), token usage và `latency_ms`. |

---

## 8. TỔNG HỢP KẾT QUẢ KIỂM THỬ & ĐO ĐẠC THỰC TẾ

- **Dynamic AI Exercise Generation (`gemini-3.5-flash-lite`, HTTP 200):**
  - Listening (EN): `5190.6 ms` | `341` prompt + `1407` completion = `1748` tokens
  - Speaking (ZH): `3109.0 ms` | `330` prompt + `824` completion = `1154` tokens
  - Reading (EN): `3815.9 ms` | `282` prompt + `1293` completion = `1575` tokens
  - Writing (ZH): `2613.0 ms` | `265` prompt + `486` completion = `751` tokens
- **Voice Tutor Turn Latency (`n=6` turns: 3 EN + 3 ZH):**
  - LLM p50: `2054.3 ms` | p95: `2633.6 ms`
  - Server Total p50: `2060.3 ms` | p95: `2639.7 ms` (~`6 ms` server overhead)
  - Trung bình `1133.7` tokens/turn (`977`–`1274`), trạng thái phát âm: `UNSUPPORTED` trên cả 6 lượt
- **Automated Verification:**
  - `pytest -v`: **`39 passed`** (20 baseline + 19 test Phases 1–4 trên `:memory:` DB)
  - `python -m tests.run_all_e2e`: **`46/46 checks passed`**
  - Frontend `tsc --noEmit`: **`0 errors`** | `next build`: **PASS (`15/15` routes)**
  - Playwright E2E (`1440x900` + `390x844`): **`9 passed, 1 skipped`** (case mobile-only trên desktop), **`0 failed`**, SHA-256 của `linguaai_dev.db` giữ nguyên
  - Alembic: `upgrade head -> downgrade -1 -> upgrade head` **PASS**
  - Docker: `docker compose config -q` **PASS**; live runtime smoke test **BLOCKED** cục bộ do Docker Desktop engine chưa chạy.
