# LinguaAI — Nền tảng Học Ngoại ngữ Thích ứng Song ngữ & Gia sư Giọng nói AI

**LinguaAI** là hệ thống monorepo học ngoại ngữ thích ứng song ngữ (**Tiếng Anh** & **Tiếng Trung Phổ thông**) xây dựng trên **Next.js 14 (TypeScript)**, **FastAPI (Async Python 3.12)**, **SQLAlchemy 2.0**, **PostgreSQL / Async SQLite**, **Redis**, và **Google Gemini (`gemini-3.5-flash-lite`)**.

Hệ thống kết hợp thuật toán ôn tập giãn cách **FSRS v4.5**, lộ trình học mở kèm đánh giá Gatekeeper `>= 80%`, trình sinh bài tập AI động cho cả 4 kỹ năng, sổ cái lỗi sai (`learning_mistakes`), và gia sư giọng nói theo kiến trúc cascaded trực tuyến—đồng thời tuân thủ nguyên tắc minh bạch kỹ thuật tuyệt đối (không số liệu giả, không điểm phát âm ảo, công bố rõ các giới hạn `UNSUPPORTED`).

> **Tài liệu liên quan:** [English (`README.md`)](./README.md) • [Case Study Kỹ thuật (`CASE_STUDY.md`)](./CASE_STUDY.md) • [Kiến trúc & Nhật ký (`ARCHITECTURE_AND_WORKLOG.md`)](./ARCHITECTURE_AND_WORKLOG.md)

---

## Kiến trúc Hệ thống

```mermaid
flowchart LR
    subgraph Client["Next.js 14 Web Client (Warm Paper UI)"]
        UI["15 Routes App Router<br/>Dashboard • Roadmap • 4 Kỹ năng • FSRS • Thi thử • Analytics"]
        Audio["Web Audio & Speech<br/>getUserMedia + AudioContext AnalyserNode VAD<br/>Browser SpeechRecognition & speechSynthesis"]
    end

    subgraph API["FastAPI Async API (/api/v1)"]
        Sec["Bảo mật & Middleware<br/>bcrypt (12) • HS256 JWT (tách type)<br/>Kiểm tra CSRF Origin • Rate Limit"]
        WS["Voice WebSocket Gateway<br/>Kiểm tra Origin CSWSH • Subprotocol/Cookie Auth<br/>Hủy Barge-in an toàn bằng asyncio.Event"]
        Engines["Domain Services<br/>FSRS v4.5 DSR • Open Roadmap & Gatekeeper<br/>Sinh bài AI động (Chống trùng SHA-256 + Quota)"]
    end

    subgraph Data["Lưu trữ & AI Bên ngoài"]
        DB[("PostgreSQL 16 / Async SQLite<br/>24 Bảng ORM • Alembic 0001–0003")]
        Cache[("Redis 7 / In-Memory Fallback<br/>Cache AI • Quota ngày • Rate Limit")]
        Gemini["Google Gemini API<br/>gemini-3.5-flash-lite (x-goog-api-key)"]
    end

    subgraph Unsupported["Các giới hạn UNSUPPORTED công bố rõ"]
        NoLive["Không có Gemini Live (0 model bidiGenerateContent)<br/>Không chấm điểm phát âm/thanh điệu âm học (score: null)<br/>Không có Server TTS (/api/v1/voice/tts -> HTTP 501)<br/>Không chấm tự động thứ tự nét chữ Hán"]
    end

    UI -- "REST + HttpOnly Cookies / Bearer" --> Sec
    Audio -- "WS JSON + Interim Transcripts" --> WS
    Sec --> Engines
    WS --> Engines
    Engines --> DB
    Engines --> Cache
    Engines -- "generateContent (Structured JSON)" --> Gemini
    WS -. "Ranh giới trung thực" .-> Unsupported
```

---

## Ma trận Năng lực Đã Kiểm chứng (REAL vs. UNSUPPORTED)

### REAL (Đã triển khai & kiểm chứng thực tế)

| Phân hệ | Phạm vi & Hành vi Đã kiểm chứng |
| :--- | :--- |
| **Giáo trình Song ngữ & Lộ trình Mở** | **Tiếng Anh** (CEFR A1–C2, IELTS Academic, TOEIC L&R) và **Tiếng Trung** (Pinyin, HSK 3.0 Cấp 1–9 đối chiếu HSK 2.0, mô phỏng nói HSKK Sơ & Trung cấp). **12 khóa học, 18 bài học tương tác** trên **lộ trình mở không khóa cứng** (mở khóa truy cập trực tiếp toàn bộ bài học) kèm theo dõi đạt chuẩn Gatekeeper `>= 80%`. |
| **Sinh Bài tập AI Động (4 Kỹ năng)** | Sử dụng `gemini-3.5-flash-lite` (header `x-goog-api-key`) cho **Nghe, Nói, Đọc, Viết** và **Chấm bài Viết bằng Gemini**. Kiểm tra chặt bằng Pydantic v2, kiểm tra ngôn ngữ/Hanzi/đáp án trắc nghiệm, chống trùng lặp bằng SHA-256, lưu DB vào bảng `generated_exercises`, cache Redis/memory, retry giới hạn, quota ngày theo người dùng, và trả lỗi trung thực HTTP `503`/`429` (không dùng fallback giả). |
| **Gia sư Giọng nói Cascaded (Chỉ trực tuyến)** | Trình duyệt `getUserMedia` + `AudioContext` `AnalyserNode` (waveform RMS/VAD) -> Browser `SpeechRecognition` (`interimResults=true`, EN/ZH) -> FastAPI WebSocket (kiểm tra Origin CSWSH, xác thực Bearer/subprotocol/cookie, hủy barge-in an toàn bằng `asyncio.Event`, tự kết nối lại exponential backoff) -> Gemini `gemini-3.5-flash-lite` kèm **Active Memory Injection** từ sổ cái `LearningMistake` thật -> Browser `speechSynthesis` (`onstart`/`onend`/`onerror` + ngắt khi barge-in + HUD đo p50/p95 và first-audio latency trực tiếp). |
| **FSRS v4.5 & Thống kê Trung thực** | Thuật toán DSR 17 trọng số (`R = (1 + t / (9 * S))^-1`), suy giảm trí nhớ theo thời gian thực (`now - last_reviewed_at`), sổ cái `LearningMistake`, gợi ý điểm yếu và Dashboard/Analytics trạng thái rỗng trung thực (không chuỗi tuần giả, không huy hiệu hay điểm fallback hardcode). |
| **Bảo mật & Sẵn sàng Production** | `bcrypt` (12 rounds), HS256 JWT phân tách claim `type` (`access` / `refresh`), xoay vòng refresh token & thu hồi trên DB (`revoked_tokens`), `/auth/demo-login` chỉ bật ở môi trường dev, kiểm tra CSRF `Origin`/`Referer` cho mutation dùng cookie (kể cả `/auth/refresh`, `/auth/logout`), HSTS ngoài dev, rate limiter cửa sổ trượt sẵn sàng cho Redis, `AUTO_FALLBACK_SQLITE` chỉ chạy ở `development`, migrations `0001`–`0003`, multi-stage Dockerfiles non-root (`appuser` / `node`) + `HEALTHCHECK` + CI. |
| **Docker Compose Production Stack (4 Services)** | Đã kiểm chứng chạy thật với `docker compose up --build -d`: cả 4 container `postgres:16-alpine`, `redis:7-alpine`, `api` (`uid=1000(appuser)`), `web` (`uid=1000(node)`) đạt `healthy`, Alembic `0003_widen_cefr_columns (head)` trên PostgreSQL 16 (`25` bảng), `/api/v1/health` xác nhận PostgreSQL + Redis hoạt động thật. Xem [FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md). |

### UNSUPPORTED (Công bố Giới hạn Trung thực)

| Tính năng | Trạng thái & Nguyên nhân Đã xác minh |
| :--- | :--- |
| **Gemini Live Audio hai chiều (`bidiGenerateContent`)** | **UNSUPPORTED.** Kiểm tra trực tiếp API xác nhận có `0` model hỗ trợ `bidiGenerateContent` trên `v1beta`/`v1alpha` cho API key hiện tại; hệ thống sử dụng pipeline cascaded (Browser STT + Gemini LLM + Browser TTS). |
| **Chấm điểm Phát âm / Thanh điệu Âm học (DSP/GOP)** | **UNSUPPORTED.** Trả về `overall_score: null`, `tone_accuracy_score: null`, `acoustic_dsp_available: false`, `pronunciation_scoring_status: "UNSUPPORTED"`. Cần tập dữ liệu âm vị/thanh điệu có nhãn và mô hình forced-alignment/GOP chuyên dụng. |
| **TTS Neural phía Server** | **UNSUPPORTED.** `/api/v1/voice/tts` và `/api/tts` trả về HTTP `501 Not Implemented` (`status: "experimental_stub"`), không scrape Google Translate trái phép. |
| **Chấm Tự động Thứ tự Nét Chữ Hán** | **UNSUPPORTED.** Bảng viết chữ Hán hiện đếm số nét người dùng viết và hiển thị hướng dẫn tham khảo (`stroke_order_guide`), chưa chấm tự động đúng hướng từng nét. |
| **AI Offline / Gia sư Giọng nói Offline** | **UNSUPPORTED.** Phụ thuộc dịch vụ nhận diện/tổng hợp giọng nói trực tuyến của trình duyệt và Gemini API. |
| **IELTS General Training & TOEIC Writing** | **UNSUPPORTED.** Trung tâm luyện thi hiện hỗ trợ IELTS Academic, TOEIC L&R, HSK 3.0 / 2.0 và mô phỏng HSKK. |

---

## Kết quả Đo Đạc & Kiểm thử Thực tế

Mọi số liệu dưới đây được ghi nhận trực tiếp từ các lượt gọi `gemini-3.5-flash-lite` và bộ kiểm thử tự động trong phiên làm việc—không suy diễn hay làm tròn ảo.

### 1. Sinh Bài tập AI Động (`gemini-3.5-flash-lite`, HTTP 200)

| Kỹ năng & Ngôn ngữ | Độ trễ End-to-End | Prompt Tokens | Completion Tokens | Tổng Tokens |
| :--- | :---: | :---: | :---: | :---: |
| **Listening (EN)** | `5190.6 ms` | `341` | `1407` | `1748` |
| **Speaking (ZH)** | `3109.0 ms` | `330` | `824` | `1154` |
| **Reading (EN)** | `3815.9 ms` | `282` | `1293` | `1575` |
| **Writing (ZH)** | `2613.0 ms` | `265` | `486` | `751` |

### 2. Độ trễ Phiên Gia sư Giọng nói (`n=6` lượt live: 3 EN + 3 ZH)

| Chỉ số | Kết quả Đo được | Ghi chú |
| :--- | :---: | :--- |
| **Độ trễ LLM (p50 / p95)** | `2054.3 ms` / `2633.6 ms` | Gọi trực tiếp `gemini-3.5-flash-lite` |
| **Tổng Độ trễ Server (p50 / p95)** | `2060.3 ms` / `2639.7 ms` | Chi phí xử lý FastAPI + DB/Mistake Ledger ~`6 ms` |
| **Số Token trung bình / lượt** | `1133.7` (`977`–`1274`) | Đã bao gồm Active Mistake Memory + 6 lượt gần nhất |
| **Trạng thái chấm phát âm** | `UNSUPPORTED` (6/6 lượt) | Phản hồi sửa ngữ pháp & ngữ nghĩa hoạt động đầy đủ |

### 3. Tổng hợp Kiểm thử Tự động

| Hạng mục | Lệnh chạy | Kết quả Thực tế |
| :--- | :--- | :--- |
| **Backend Offline (`pytest`)** | `cd apps/api && pytest -m "not live_gemini" -q` | **`41 passed`** (offline tất định với `GEMINI_API_KEY=""`, DB `:memory:` cô lập, 0 gọi mạng) |
| **Backend Live Gemini (Opt-in)** | `RUN_LIVE_GEMINI_TESTS=1 pytest -m live_gemini -v` | **`4 passed`** (giới hạn cứng 5 request live `gemini-3.5-flash-lite`) |
| **Backend E2E Suite** | `cd apps/api && python -m tests.run_all_e2e` | **`46/46 checks passed`** (offline tất định trong CI, Phases 1–6) |
| **Frontend Typecheck & Build** | `cd apps/web && npx tsc --noEmit && npm run build` | **`0` lỗi TypeScript**, build thành công **`15/15` routes** |
| **Playwright Browser E2E (Docker Stack)** | `DOCKER_ACCEPTANCE=1 E2E_BASE_URL=http://localhost:13000 npx playwright test` | **`11 passed, 3 skipped`** (lọc viewport), **`0 failed`** trên Docker Postgres 16 + Redis 7 + API/Web non-root (`linguaai_dev.db` giữ nguyên SHA-256) |
| **Alembic Migration** | `alembic upgrade head -> downgrade -1 -> upgrade head` | **PASS** trên PostgreSQL 16 (`0003_widen_cefr_columns (head)`) và SQLite cô lập |
| **Docker Compose Runtime** | `docker compose up --build -d` + `/api/v1/health` | **PASS** (4/4 container `healthy`, non-root `uid=1000`, Postgres + Redis live). Chi tiết tại [FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md). |

---

## Ảnh chụp Giao diện Thực tế (Playwright E2E)

| Dashboard (Trạng thái rỗng trung thực & Radar) | Lộ trình Học Mở (EN / ZH) |
| :---: | :---: |
| ![Dashboard Desktop](docs/screenshots/dashboard-desktop.png) | ![Roadmap Desktop](docs/screenshots/roadmap-desktop.png) |
| **Phòng Đọc hiểu AI Động** | **Voice Studio (Cascaded & Công bố UNSUPPORTED)** |
| ![Reading Desktop](docs/screenshots/reading-desktop.png) | ![Voice Studio Desktop](docs/screenshots/voice-studio-desktop.png) |
| **Phân tích Thích ứng & Sổ cái Lỗi sai** | **Menu Mobile (`390x844`)** |
| ![Analytics Desktop](docs/screenshots/analytics-desktop.png) | ![Mobile Drawer](docs/screenshots/mobile-drawer.png) |

---

## Khởi chạy & Kiểm thử

### 1. Cấu hình Biến môi trường

```bash
cp .env.example .env
# Điền GEMINI_API_KEY để sử dụng tính năng sinh bài tập động & Voice Tutor.
# Khi chạy APP_ENV != development, bắt buộc đặt JWT_SECRET_KEY >= 32 ký tự.
```

### 2. Chạy Local Development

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

*(Trên Windows có thể dùng [`start.bat`](./start.bat), [`stop.bat`](./stop.bat) và [`verify_all.bat`](./verify_all.bat). Ở chế độ `APP_ENV=development`, tài khoản mẫu `learner@lingua.ai` / `LinguaAI@2026` được seed tự động.)*

### 3. Chạy Bộ Kiểm thử

```bash
# Backend tests (chạy trên sqlite+aiosqlite:///:memory: cô lập)
cd apps/api
pytest -v
python -m tests.run_all_e2e

# Frontend typecheck, production build & Playwright E2E
cd apps/web
npx tsc --noEmit
npm run build
npx playwright test
```

---

## Tài liệu Chuyên sâu

- **[`CASE_STUDY.md`](./CASE_STUDY.md)** — Phân tích chi tiết các quyết định kỹ thuật: lộ trình mở, suy giảm trí nhớ FSRS v4.5, pipeline sinh bài AI & chống trùng SHA-256, xử lý gốc lỗi pool SQLAlchemy khi hủy barge-in WebSocket, bảo mật và các giới hạn hệ thống.
- **[`ARCHITECTURE_AND_WORKLOG.md`](./ARCHITECTURE_AND_WORKLOG.md)** — Kiến trúc hệ thống đồng bộ với mã nguồn thực tế (24 bảng ORM, AI layer, cây thư mục) và nhật ký hoàn thiện Phases 0–6.
- **[`README.md`](./README.md)** — Phiên bản tiếng Anh chính thức cho portfolio.
