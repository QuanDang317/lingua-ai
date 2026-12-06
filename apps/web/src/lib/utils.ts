import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// Global reference cache to prevent Chromium V8 garbage collection bug
const activeUtterances = new Set<SpeechSynthesisUtterance>();
const activeTimers = new Set<ReturnType<typeof setTimeout>>();
let isVoicesListenerRegistered = false;

export interface SpeakAudioOptions {
  rate?: number;
  onStart?: () => void;
  onEnd?: () => void;
  onError?: (err: string) => void;
}

/**
 * Stop any active browser speech synthesis playback and clear pending timers.
 */
export function stopNativeAudio(): void {
  activeTimers.forEach((timer) => {
    clearTimeout(timer);
  });
  activeTimers.clear();
  activeUtterances.clear();

  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // ignore cancel errors on torn-down pages
    }
  }
}

/**
 * Browser Web Speech API speaker (no external unofficial TTS scraping).
 */
export function speakNativeAudio(
  text: string,
  lang: "en" | "zh" = "zh",
  optionsOrRate: SpeakAudioOptions | number = 0.95
): void {
  if (typeof window === "undefined" || !text) {
    return;
  }

  const options: SpeakAudioOptions =
    typeof optionsOrRate === "number"
      ? { rate: optionsOrRate }
      : optionsOrRate;

  const rate = options.rate ?? 0.95;

  if (!("speechSynthesis" in window)) {
    options.onError?.("Trình duyệt không hỗ trợ Web Speech Synthesis API.");
    return;
  }

  try {
    stopNativeAudio();

    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
    }

    if (
      !isVoicesListenerRegistered &&
      typeof window.speechSynthesis.onvoiceschanged !== "undefined"
    ) {
      window.speechSynthesis.onvoiceschanged = () => {};
      isVoicesListenerRegistered = true;
    }

    let matchedVoice: SpeechSynthesisVoice | undefined;
    const voices = window.speechSynthesis.getVoices();
    if (voices && voices.length > 0) {
      const targetPrefix = lang === "zh" ? "zh" : "en";
      matchedVoice = voices.find((v) => {
        const vLang = v.lang.toLowerCase().replace("_", "-");
        return vLang.startsWith(targetPrefix);
      });
    }

    if (voices.length > 0 && lang === "zh" && !matchedVoice) {
      options.onError?.("Trình duyệt chưa cài đặt giọng đọc tiếng Trung (zh-CN).");
      return;
    }

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === "zh" ? "zh-CN" : "en-US";
    utterance.rate = rate;

    if (matchedVoice) {
      utterance.voice = matchedVoice;
    }

    let hasStarted = false;
    let settled = false;
    let speakDelayId: ReturnType<typeof setTimeout> | null = null;
    let startTimeoutId: ReturnType<typeof setTimeout> | null = null;
    let stallTimeoutId: ReturnType<typeof setTimeout> | null = null;

    const clearUtteranceTimers = () => {
      for (const id of [speakDelayId, startTimeoutId, stallTimeoutId]) {
        if (id !== null) {
          clearTimeout(id);
          activeTimers.delete(id);
        }
      }
      speakDelayId = null;
      startTimeoutId = null;
      stallTimeoutId = null;
    };

    activeUtterances.add(utterance);

    utterance.onstart = () => {
      if (!activeUtterances.has(utterance) || settled) return;
      hasStarted = true;
      if (startTimeoutId !== null) {
        clearTimeout(startTimeoutId);
        activeTimers.delete(startTimeoutId);
        startTimeoutId = null;
      }
      // Safety fallback only if browser SpeechSynthesis stalls and never emits onend
      const maxPlaybackMs = Math.max(15000, Math.min(60000, text.length * 250));
      stallTimeoutId = setTimeout(() => {
        if (!settled && activeUtterances.has(utterance)) {
          settled = true;
          clearUtteranceTimers();
          activeUtterances.delete(utterance);
          options.onEnd?.();
        }
      }, maxPlaybackMs);
      activeTimers.add(stallTimeoutId);
      options.onStart?.();
    };

    utterance.onend = () => {
      if (!activeUtterances.has(utterance) || settled) return;
      settled = true;
      clearUtteranceTimers();
      activeUtterances.delete(utterance);
      options.onEnd?.();
    };

    utterance.onerror = (event: SpeechSynthesisErrorEvent) => {
      if (!activeUtterances.has(utterance) || settled) return;
      settled = true;
      clearUtteranceTimers();
      activeUtterances.delete(utterance);
      const errMsg = event?.error
        ? `SpeechSynthesis error: ${event.error}`
        : "Không thể phát âm thanh qua trình duyệt.";
      options.onError?.(errMsg);
    };

    speakDelayId = setTimeout(() => {
      if (!activeUtterances.has(utterance) || settled) return;
      try {
        window.speechSynthesis.speak(utterance);
      } catch (err) {
        settled = true;
        clearUtteranceTimers();
        activeUtterances.delete(utterance);
        options.onError?.(
          err instanceof Error ? err.message : "Lỗi khởi chạy SpeechSynthesis."
        );
      }
    }, 10);
    activeTimers.add(speakDelayId);

    // Fallback only if browser refuses to start playback at all
    startTimeoutId = setTimeout(() => {
      if (!hasStarted && !settled && activeUtterances.has(utterance)) {
        settled = true;
        clearUtteranceTimers();
        activeUtterances.delete(utterance);
        try {
          window.speechSynthesis.cancel();
        } catch {
          // ignore
        }
        options.onError?.("SpeechSynthesis không phản hồi (start timeout).");
      }
    }, 3500);
    activeTimers.add(startTimeoutId);
  } catch (err) {
    const msg =
      err instanceof Error ? err.message : "Lỗi SpeechSynthesis không xác định.";
    console.warn("SpeechSynthesis error:", err);
    options.onError?.(msg);
  }
}
