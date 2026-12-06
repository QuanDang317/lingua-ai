import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// Global reference cache to prevent Chromium V8 garbage collection bug
const activeUtterances = new Set<SpeechSynthesisUtterance>();
let isVoicesListenerRegistered = false;

export interface SpeakAudioOptions {
  rate?: number;
  onStart?: () => void;
  onEnd?: () => void;
  onError?: () => void;
}

/**
 * Stop any active browser speech synthesis playback.
 */
export function stopNativeAudio(): void {
  if (typeof window !== "undefined") {
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
    activeUtterances.clear();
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
    options.onError?.();
    return;
  }

  try {
    stopNativeAudio();

    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
    }

    if (!isVoicesListenerRegistered && typeof window.speechSynthesis.onvoiceschanged !== "undefined") {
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

    if (lang === "zh" && !matchedVoice) {
      options.onError?.();
      return;
    }

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === "zh" ? "zh-CN" : "en-US";
    utterance.rate = rate;

    if (matchedVoice) {
      utterance.voice = matchedVoice;
    }

    let hasStarted = false;
    activeUtterances.add(utterance);

    utterance.onstart = () => {
      hasStarted = true;
      options.onStart?.();
    };

    utterance.onend = () => {
      activeUtterances.delete(utterance);
      options.onEnd?.();
    };

    utterance.onerror = () => {
      activeUtterances.delete(utterance);
      options.onError?.();
    };

    setTimeout(() => {
      try {
        window.speechSynthesis.speak(utterance);
      } catch {
        activeUtterances.delete(utterance);
        options.onError?.();
      }
    }, 10);

    setTimeout(() => {
      if (!hasStarted) {
        activeUtterances.delete(utterance);
        try {
          window.speechSynthesis.cancel();
        } catch {
          // ignore
        }
        options.onError?.();
      }
    }, 500);
  } catch (err) {
    console.warn("SpeechSynthesis error:", err);
    options.onError?.();
  }
}
