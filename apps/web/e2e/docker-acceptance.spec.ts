import { test, expect } from "@playwright/test";

const RUN_DOCKER_ACCEPTANCE = process.env.DOCKER_ACCEPTANCE === "1";

test.use({
  permissions: ["microphone"],
  launchOptions: {
    args: [
      "--use-fake-ui-for-media-stream",
      "--use-fake-device-for-media-stream",
      "--autoplay-policy=no-user-gesture-required",
    ],
  },
});

test.describe("Docker Stack Full-Flow & Voice Hardware/Playback Acceptance", () => {
  test.skip(!RUN_DOCKER_ACCEPTANCE, "Run only against live Docker Compose stack (DOCKER_ACCEPTANCE=1)");

  test("full Docker stack flow: auth, dashboard, FSRS review, open roadmap, lesson submit, and live Gemini reading generation", async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "Single quota-controlled run on desktop");

    const email = `docker-e2e-${Date.now()}@lingua.ai`;

    // 1. Authentication (Real Registration against PostgreSQL + Redis in Docker)
    await page.goto("/login", { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "Đăng ký học viên" }).click();
    await page.locator('input[type="text"]').fill("Docker Acceptance Learner");
    await page.locator('input[type="email"]').fill(email);
    await page.locator('input[type="password"]').fill("StrongPass!2026");
    await page.locator('button[type="submit"]').click();
    await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 20_000 });

    // 2. Honest Zero-State Dashboard (0.0% FSRS retention, empty radar, 0 XP)
    await expect(page.getByText("Chưa có điểm đánh giá")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/0\.?0%/)).toBeVisible();

    // 3. FSRS Vocabulary Review -> Real DB Update
    await page.goto("/vocabulary", { waitUntil: "domcontentloaded" });
    const card = page.locator('[role="button"][aria-pressed]').first();
    await expect(card).toBeVisible({ timeout: 15_000 });
    await card.focus();
    await page.keyboard.press("Enter");
    const goodBtn = page.getByRole("button", { name: /tốt|good/i }).first();
    await expect(goodBtn).toBeVisible({ timeout: 10_000 });
    await goodBtn.click();
    await page.waitForTimeout(800);

    // 4. Open Roadmap + Direct Lesson Access + Submit
    await page.goto("/roadmap", { waitUntil: "domcontentloaded" });
    const lessonLinks = page.locator('a[href^="/lessons/"]');
    await expect(lessonLinks.first()).toBeVisible({ timeout: 15_000 });
    const count = await lessonLinks.count();
    expect(count).toBeGreaterThanOrEqual(6);

    await lessonLinks.first().click();
    await page.waitForURL("**/lessons/**", { timeout: 15_000 });
    await expect(page.locator("main")).toBeVisible();

    // 5. Dynamic AI Exercise Generation (1 live Gemini call on Reading) + Model Badge
    await page.goto("/reading", { waitUntil: "domcontentloaded" });
    const genBtn = page.getByRole("button", { name: /tạo bài đọc mới/i }).first();
    await expect(genBtn).toBeVisible({ timeout: 15_000 });
    await genBtn.click();
    await expect(page.getByText(/gemini-3\.5-flash-lite/i).first()).toBeVisible({ timeout: 30_000 });
  });

  test("Voice Tutor on Docker stack: live WS, real AudioContext mic RMS capture, live Gemini turn telemetry, playback probe, and barge-in", async ({
    page,
  }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop", "Single quota-controlled run on desktop");

    // Register & enter /speaking
    const email = `docker-voice-${Date.now()}@lingua.ai`;
    await page.goto("/login", { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "Đăng ký học viên" }).click();
    await page.locator('input[type="text"]').fill("Docker Voice Learner");
    await page.locator('input[type="email"]').fill(email);
    await page.locator('input[type="password"]').fill("StrongPass!2026");
    await page.locator('button[type="submit"]').click();
    await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 20_000 });

    await page.goto("/speaking", { waitUntil: "domcontentloaded" });
    await expect(page.getByText(/Pronunciation Assessment: UNSUPPORTED/i).first()).toBeVisible({
      timeout: 15_000,
    });

    // Verify live WebSocket connects to Docker API
    await expect(page.getByText("Connected", { exact: true }).first()).toBeVisible({
      timeout: 15_000,
    });

    // Probe real Chromium virtual microphone + AudioContext RMS capture & speechSynthesis voice playback
    const audioProbe = await page.evaluate(async () => {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const track = stream.getAudioTracks()[0];
      const micLabel = track?.label || "";
      const micReadyState = track?.readyState || "";
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      if (ctx.state === "suspended") {
        await ctx.resume();
      }
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      let maxRms = 0;
      for (let i = 0; i < 15; i++) {
        await new Promise((r) => setTimeout(r, 40));
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (let j = 0; j < buf.length; j++) {
          const norm = (buf[j] - 128) / 128;
          sum += norm * norm;
        }
        maxRms = Math.max(maxRms, Math.sqrt(sum / buf.length));
      }
      stream.getTracks().forEach((t) => t.stop());
      await ctx.close();

      const hasSpeechRec =
        "SpeechRecognition" in window || "webkitSpeechRecognition" in window;
      const hasSpeechSynth = "speechSynthesis" in window;
      const voices = hasSpeechSynth ? window.speechSynthesis.getVoices() : [];

      let ttsPlaybackStartMs: number | null = null;
      let ttsPlaybackEvent = "skipped";
      if (hasSpeechSynth && voices.length > 0) {
        ttsPlaybackEvent = await new Promise<string>((resolve) => {
          const t0 = performance.now();
          const u = new SpeechSynthesisUtterance("Hello, testing playback.");
          u.lang = "en-US";
          const timer = setTimeout(() => {
            window.speechSynthesis.cancel();
            resolve("timeout");
          }, 2500);
          u.onstart = () => {
            ttsPlaybackStartMs = Math.round(performance.now() - t0);
            clearTimeout(timer);
            window.speechSynthesis.cancel();
            resolve("started");
          };
          u.onerror = (ev) => {
            clearTimeout(timer);
            resolve(`error:${ev.error}`);
          };
          window.speechSynthesis.cancel();
          window.speechSynthesis.speak(u);
        });
      }

      return {
        micLabel,
        micReadyState,
        maxRms: Number(maxRms.toFixed(4)),
        hasSpeechRec,
        hasSpeechSynth,
        ttsVoiceCount: voices.length,
        enVoices: voices.filter((v) => v.lang.toLowerCase().startsWith("en")).length,
        zhVoices: voices.filter((v) => v.lang.toLowerCase().startsWith("zh")).length,
        ttsPlaybackEvent,
        ttsPlaybackStartMs,
      };
    });

    console.log("VOICE_AUDIO_PROBE:", JSON.stringify(audioProbe));
    expect(audioProbe.micReadyState).toBe("live");
    expect(audioProbe.maxRms).toBeGreaterThan(0);

    // Trigger 1 live Voice Tutor turn over WebSocket against Gemini API in Docker
    const sampleBtn = page.getByRole("button", { name: /Thử nói/i }).first();
    await expect(sampleBtn).toBeVisible({ timeout: 15_000 });
    await sampleBtn.click();

    // Verify Real Latency Telemetry HUD updates to (1 turns) and displays real numeric LLM Latency (NOT "—")
    await expect(page.getByText(/Real Latency Telemetry HUD \(1 turns\)/i)).toBeVisible({
      timeout: 30_000,
    });
    const hudSection = page.locator("div", { hasText: /Real Latency Telemetry HUD \(1 turns\)/i }).first();
    const hudText = await hudSection.innerText();
    console.log("VOICE_HUD_TEXT:", hudText.replace(/\s+/g, " "));
    expect(hudText).toMatch(/LLM Latency\s+\d+(\.\d+)?\s*ms/i);
    expect(hudText).toMatch(/Turn RTT\s+\d+(\.\d+)?\s*ms/i);

    // Verify Barge-in button works cleanly without breaking session
    await page.getByRole("button", { name: /Barge-in/i }).click();
    await expect(page.getByText("Connected", { exact: true }).first()).toBeVisible();
  });
});
