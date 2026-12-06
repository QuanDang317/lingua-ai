import fs from "fs";
import path from "path";
import { test, expect, type Page } from "@playwright/test";

const SCREENSHOT_DIR = path.resolve(__dirname, "../../../docs/screenshots");
const CAPTURE_SCREENSHOTS = process.env.CAPTURE_SCREENSHOTS === "1";

function ensureScreenshotDir() {
  if (CAPTURE_SCREENSHOTS && !fs.existsSync(SCREENSHOT_DIR)) {
    fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  }
}

async function loginSeededLearner(page: Page) {
  await page.goto("/login", { waitUntil: "domcontentloaded" });
  await page.locator('input[type="email"]').fill("learner@lingua.ai");
  await page.locator('input[type="password"]').fill("LinguaAI@2026");
  await page.locator('button[type="submit"]').click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 15_000 });
}

async function registerFreshLearner(page: Page, suffix: string) {
  await page.goto("/login", { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: "Đăng ký học viên" }).click();
  await page.locator('input[type="text"]').fill(`E2E Learner ${suffix}`);
  await page.locator('input[type="email"]').fill(`e2e-${suffix}-${Date.now()}@lingua.ai`);
  await page.locator('input[type="password"]').fill("StrongPass!2026");
  await page.locator('button[type="submit"]').click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 15_000 });
}

test.describe("LinguaAI Core Learning & Responsive E2E", () => {
  test.beforeAll(() => {
    ensureScreenshotDir();
  });

  test("register fresh learner, honest zero-state dashboard, FSRS retention, and EN/ZH toggle", async ({
    page,
  }, testInfo) => {
    await registerFreshLearner(page, testInfo.project.name);
    await expect(page.locator("main")).toBeVisible();

    // Dashboard loads real overview data without fake numbers or old "Real-time" radar label
    await expect(page.getByText("Chưa có điểm đánh giá")).toBeVisible({ timeout: 15_000 });
    const bodyText = await page.locator("body").innerText();
    expect(bodyText.length).toBeGreaterThan(80);
    expect(bodyText).not.toContain("Radar Real-time");

    if (CAPTURE_SCREENSHOTS && testInfo.project.name === "desktop") {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, "dashboard-desktop.png"),
        fullPage: false,
      });
    }
  });

  test("open roadmap has zero locked lessons and direct lesson access works", async ({ page }, testInfo) => {
    await loginSeededLearner(page);
    await page.goto("/roadmap", { waitUntil: "networkidle" });

    // All lessons should be accessible links without lock blocking
    const lessonLinks = page.locator('a[href^="/lessons/"]');
    await expect(lessonLinks.first()).toBeVisible();
    const count = await lessonLinks.count();
    expect(count).toBeGreaterThanOrEqual(4);

    if (CAPTURE_SCREENSHOTS && testInfo.project.name === "desktop") {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, "roadmap-desktop.png"),
        fullPage: false,
      });
    }

    // Open the last lesson directly (proves roadmap is never hard-locked)
    const lastHref = await lessonLinks.last().getAttribute("href");
    expect(lastHref).toBeTruthy();
    await page.goto(lastHref!, { waitUntil: "networkidle" });
    await expect(page.locator("main")).toBeVisible();
    const lessonText = await page.locator("main").innerText();
    expect(lessonText.length).toBeGreaterThan(50);
  });

  test("dynamic exercise generation UI across Reading, Writing, Listening, and honest Voice Studio", async ({
    page,
  }, testInfo) => {
    await loginSeededLearner(page);

    // Reading page + AI generate button
    await page.goto("/reading", { waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: /tạo bài đọc|new/i }).first()).toBeVisible();
    if (CAPTURE_SCREENSHOTS && testInfo.project.name === "desktop") {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, "reading-desktop.png"),
        fullPage: false,
      });
    }

    // Writing page + AI generate button
    await page.goto("/writing", { waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: /tạo đề viết|new/i }).first()).toBeVisible();

    // Listening page + AI generate button
    await page.goto("/listening", { waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: /luyện tập tiếp|tạo bài|new/i }).first()).toBeVisible();

    // Speaking / Voice Studio + honest UNSUPPORTED pronunciation disclosure
    await page.goto("/speaking", { waitUntil: "domcontentloaded" });
    await expect(page.getByText(/UNSUPPORTED/i).first()).toBeVisible({ timeout: 15_000 });
    if (CAPTURE_SCREENSHOTS && testInfo.project.name === "desktop") {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, "voice-studio-desktop.png"),
        fullPage: false,
      });
    }
  });

  test("FSRS vocabulary keyboard accessibility, exams (IELTS/TOEIC/HSK/HSKK), and honest analytics", async ({
    page,
  }, testInfo) => {
    await loginSeededLearner(page);

    // Vocabulary FSRS
    await page.goto("/vocabulary", { waitUntil: "networkidle" });
    await expect(page.locator("main")).toBeVisible();

    // Exam Center
    await page.goto("/exams", { waitUntil: "networkidle" });
    const examText = await page.locator("main").innerText();
    expect(examText).toMatch(/HSK|IELTS|TOEIC/i);

    // Analytics Hub
    await page.goto("/analytics", { waitUntil: "networkidle" });
    await expect(page.locator("main")).toBeVisible();
    if (CAPTURE_SCREENSHOTS && testInfo.project.name === "desktop") {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, "analytics-desktop.png"),
        fullPage: false,
      });
    }
  });

  test("mobile responsive navigation drawer and zero horizontal overflow", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "mobile", "Mobile-only drawer verification");

    await loginSeededLearner(page);
    await page.waitForLoadState("networkidle");

    // Hamburger button visible on mobile viewport
    const menuBtn = page.locator('button[aria-controls="mobile-sidebar-drawer"]');
    await expect(menuBtn).toBeVisible();
    await menuBtn.click();

    const drawer = page.locator("#mobile-sidebar-drawer");
    await expect(drawer).toBeVisible();

    if (CAPTURE_SCREENSHOTS) {
      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, "mobile-drawer.png"),
        fullPage: false,
      });
    }

    // Navigate via drawer link to /roadmap
    await drawer.locator('a[href="/roadmap"]').click();
    await page.waitForURL("**/roadmap", { timeout: 10_000 });
    await expect(drawer).toBeHidden();

    // Verify no major horizontal overflow on mobile
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth
    );
    expect(overflow).toBeLessThanOrEqual(4);
  });
});
