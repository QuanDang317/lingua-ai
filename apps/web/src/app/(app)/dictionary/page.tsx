"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  BookOpen,
  BookmarkPlus,
  CheckCircle2,
  Languages,
  Loader2,
  Mic,
  MicOff,
  RefreshCw,
  Search,
  Volume2,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { apiClient } from "@/lib/api";
import { cn, speakNativeAudio, stopNativeAudio } from "@/lib/utils";
import { IpaBadge } from "@/components/IpaBadge";
import {
  DictionaryEntryItem,
  LanguageCode,
  TranslateAndAnalyzeResponse,
} from "@/types";

const SAMPLE_SENTENCES = [
  {
    lang: "zh",
    label: "Câu Tiếng Trung (HSK)",
    text: "你好！我想提高我的商业英语和中文水平。",
  },
  {
    lang: "en",
    label: "Câu Tiếng Anh (IELTS/TOEIC)",
    text: "We need to negotiate the contract terms before launching the sustainable strategy.",
  },
  {
    lang: "vi",
    label: "Câu Tiếng Việt → Trung & Anh",
    text: "Tôi muốn đặt lịch hẹn phỏng vấn và cải thiện kỹ năng giao tiếp mỗi ngày.",
  },
  {
    lang: "zh",
    label: "Từ ghép Tiếng Trung",
    text: "人工智能与环境保护",
  },
];

function computeTranscriptMatchPercent(target: string, spoken: string): number {
  const clean = (s: string) =>
    s
      .toLowerCase()
      .replace(/[.,!?，。！？、；：“”‘’"'\s-]+/g, "")
      .trim();
  const a = clean(target);
  const b = clean(spoken);
  if (!a || !b) return 0;
  if (a === b) return 100;

  const remaining = new Map<string, number>();
  for (const ch of Array.from(b)) {
    remaining.set(ch, (remaining.get(ch) ?? 0) + 1);
  }
  const charsA = Array.from(a);
  const charsB = Array.from(b);
  let matches = 0;
  for (const ch of charsA) {
    const count = remaining.get(ch) ?? 0;
    if (count > 0) {
      matches += 1;
      remaining.set(ch, count - 1);
    }
  }
  const ratio = matches / Math.max(charsA.length, charsB.length);
  return Math.min(100, Math.max(0, Math.round(ratio * 100)));
}

export default function DictionaryAndTranslatorPage() {
  const { activeLanguage } = useApp();

  // Translator state
  const [inputText, setInputText] = useState<string>(
    activeLanguage === "zh"
      ? "你好！我想提高我的商业英语和中文水平。"
      : "We need to negotiate the contract terms before launching the sustainable strategy."
  );
  const [translationResult, setTranslationResult] =
    useState<TranslateAndAnalyzeResponse | null>(null);
  const [translating, setTranslating] = useState<boolean>(false);

  // Voice Input (STT) state for translator input box
  const [micInputLang, setMicInputLang] = useState<"zh-CN" | "en-US" | "vi-VN">(
    activeLanguage === "zh" ? "zh-CN" : "en-US"
  );
  const [isRecordingInput, setIsRecordingInput] = useState<boolean>(false);
  const [voiceStatusMessage, setVoiceStatusMessage] = useState<string | null>(
    null
  );
  const recognitionRef = useRef<any>(null);

  // Pronunciation practice (Shadowing) state
  const [practicingTarget, setPracticingTarget] = useState<{
    text: string;
    lang: "zh" | "en";
    phonetic?: string;
  } | null>(null);
  const [isRecordingPractice, setIsRecordingPractice] =
    useState<boolean>(false);
  const [practiceEvaluation, setPracticeEvaluation] = useState<{
    spokenText: string;
    score: number;
    feedback: string;
  } | null>(null);

  // Dictionary search state
  const [dictQuery, setDictQuery] = useState<string>("");
  const [dictFilterLang, setDictFilterLang] = useState<"all" | LanguageCode>(
    "all"
  );
  const [dictEntries, setDictEntries] = useState<DictionaryEntryItem[]>([]);
  const [loadingDict, setLoadingDict] = useState<boolean>(true);
  const [savedTerms, setSavedTerms] = useState<Record<string, string>>({});
  const [savingTerm, setSavingTerm] = useState<string | null>(null);

  const handleTranslate = useCallback(async (textToTranslate: string) => {
    const trimmed = textToTranslate.trim();
    if (!trimmed) return;
    setTranslating(true);
    try {
      const res = await apiClient.translateAndAnalyze({
        text: trimmed,
        source_lang: "auto",
        target_lang: "vi",
      });
      setTranslationResult(res);
    } catch (error) {
      console.error("Failed to translate text:", error);
    } finally {
      setTranslating(false);
    }
  }, []);

  const loadDictionaryEntries = useCallback(
    async (queryText: string, langFilter: "all" | LanguageCode) => {
      setLoadingDict(true);
      try {
        const items = await apiClient.searchDictionary(
          queryText,
          langFilter,
          36
        );
        setDictEntries(items);
      } catch (error) {
        console.error("Failed to search dictionary:", error);
      } finally {
        setLoadingDict(false);
      }
    },
    []
  );

  useEffect(() => {
    handleTranslate(inputText);
    return () => {
      stopNativeAudio();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadDictionaryEntries(dictQuery, dictFilterLang);
    }, 220);
    return () => clearTimeout(timer);
  }, [dictQuery, dictFilterLang, loadDictionaryEntries]);

  // Voice Input for Translator Textarea
  const handleToggleVoiceInput = () => {
    if (isRecordingInput) {
      try {
        recognitionRef.current?.stop();
      } catch {
        // ignore
      }
      setIsRecordingInput(false);
      return;
    }

    const SpeechRecognitionAPI =
      typeof window !== "undefined"
        ? (window as any).SpeechRecognition ||
          (window as any).webkitSpeechRecognition
        : null;

    if (!SpeechRecognitionAPI) {
      setVoiceStatusMessage(
        "Trình duyệt hiện tại không hỗ trợ nhận diện giọng nói trực tuyến (Web Speech API / SpeechRecognition). Vui lòng dùng Chrome/Edge bản mới hoặc gõ trực tiếp văn bản vào ô bên trên."
      );
      return;
    }

    try {
      stopNativeAudio();
      const recognition = new SpeechRecognitionAPI();
      recognition.lang = micInputLang;
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;
      recognitionRef.current = recognition;

      recognition.onstart = () => {
        setIsRecordingInput(true);
        setVoiceStatusMessage(
          `Đang nghe bạn nói (${
            micInputLang === "zh-CN"
              ? "Tiếng Trung"
              : micInputLang === "en-US"
              ? "Tiếng Anh"
              : "Tiếng Việt"
          })... Hãy nói từ hoặc câu cần dịch.`
        );
      };

      recognition.onresult = (event: any) => {
        const transcript = event?.results?.[0]?.[0]?.transcript || "";
        if (transcript.trim()) {
          setInputText(transcript.trim());
          setVoiceStatusMessage(`Đã nhận diện giọng nói: "${transcript.trim()}"`);
          handleTranslate(transcript.trim());
        }
      };

      recognition.onerror = (event: any) => {
        setIsRecordingInput(false);
        const code = String(event?.error || "");
        setVoiceStatusMessage(
          code === "not-allowed" || code === "service-not-allowed"
            ? "Quyền truy cập Microphone bị từ chối. Hãy cấp quyền Micro cho trang web trong trình duyệt hoặc gõ trực tiếp câu cần dịch."
            : code === "audio-capture"
              ? "Không tìm thấy thiết bị Microphone đang hoạt động."
              : "Không thu được âm thanh từ Mic. Bạn có thể kiểm tra quyền Mic hoặc gõ trực tiếp câu cần dịch."
        );
      };

      recognition.onend = () => {
        setIsRecordingInput(false);
      };

      recognition.start();
    } catch (err) {
      setIsRecordingInput(false);
      setVoiceStatusMessage(
        err instanceof Error && err.message
          ? `Không thể khởi chạy nhận diện giọng nói: ${err.message}`
          : "Không thể khởi chạy nhận diện giọng nói trên trình duyệt."
      );
    }
  };

  // Start Pronunciation Shadowing Practice on any sentence or word
  const handleStartPronunciationPractice = (
    targetText: string,
    lang: "zh" | "en",
    phonetic?: string
  ) => {
    setPracticingTarget({ text: targetText, lang, phonetic });
    setPracticeEvaluation(null);
    speakNativeAudio(targetText, lang, 0.95);
  };

  const handleRecordPronunciationPractice = () => {
    if (!practicingTarget) return;

    if (isRecordingPractice) {
      try {
        recognitionRef.current?.stop();
      } catch {
        // ignore
      }
      setIsRecordingPractice(false);
      return;
    }

    const SpeechRecognitionAPI =
      typeof window !== "undefined"
        ? (window as any).SpeechRecognition ||
          (window as any).webkitSpeechRecognition
        : null;

    if (!SpeechRecognitionAPI) {
      setPracticeEvaluation({
        spokenText: "(Trình duyệt không hỗ trợ Web Speech API)",
        score: 0,
        feedback:
          "Trình duyệt hiện tại không hỗ trợ nhận diện giọng nói (Web Speech API) — không thể chấm điểm giọng nói.",
      });
      return;
    }

    try {
      stopNativeAudio();
      const recognition = new SpeechRecognitionAPI();
      recognition.lang = practicingTarget.lang === "zh" ? "zh-CN" : "en-US";
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;
      recognitionRef.current = recognition;

      recognition.onstart = () => {
        setIsRecordingPractice(true);
      };

      recognition.onresult = (event: any) => {
        const spoken = String(event?.results?.[0]?.[0]?.transcript || "").trim();
        if (!spoken) {
          setPracticeEvaluation({
            spokenText: "(Không nhận diện được lời nói)",
            score: 0,
            feedback:
              "Trình duyệt không nhận diện được văn bản từ Microphone. Vui lòng nói rõ hơn và thử lại.",
          });
          return;
        }
        const score = computeTranscriptMatchPercent(practicingTarget.text, spoken);
        setPracticeEvaluation({
          spokenText: spoken,
          score,
          feedback:
            score >= 85
              ? "Văn bản nhận diện (STT) khớp cao với câu mục tiêu. Lưu ý: chỉ đo độ khớp chữ nhận diện, không chấm phát âm âm vị hay thanh điệu."
              : "Văn bản nhận diện (STT) chưa khớp hoàn toàn với câu mục tiêu. Hãy nghe chậm 0.75x và thử đọc lại (chỉ so khớp chữ nhận diện, không chấm âm học).",
        });
      };

      recognition.onerror = (event: any) => {
        setIsRecordingPractice(false);
        const code = String(event?.error || "");
        setPracticeEvaluation({
          spokenText: "(Không thu được âm thanh)",
          score: 0,
          feedback:
            code === "not-allowed" || code === "service-not-allowed"
              ? "Quyền truy cập Microphone bị từ chối. Hãy cấp quyền Micro trong cài đặt trình duyệt."
              : code === "audio-capture"
                ? "Không tìm thấy thiết bị Microphone khả dụng."
                : "Không thể thu âm hoặc chưa có quyền Microphone — không chấm điểm mô phỏng.",
        });
      };

      recognition.onend = () => {
        setIsRecordingPractice(false);
      };

      recognition.start();
    } catch (err) {
      setIsRecordingPractice(false);
      setPracticeEvaluation({
        spokenText: "(Lỗi khởi chạy Micro)",
        score: 0,
        feedback:
          err instanceof Error && err.message
            ? err.message
            : "Không thể khởi chạy Web Speech Recognition.",
      });
    }
  };

  const handleSaveToFSRS = async (item: {
    language_code: LanguageCode;
    term: string;
    phonetic: string;
    sino_vietnamese?: string | null;
    part_of_speech: string;
    meaning_vi: string;
    meaning_en: string;
    example_target?: string;
    example_vi?: string;
    level_tag: string;
  }) => {
    setSavingTerm(item.term);
    try {
      const res = await apiClient.saveVoiceVocabToFSRS(item.language_code, {
        term: item.term,
        phonetic: item.phonetic,
        sino_vietnamese: item.sino_vietnamese,
        part_of_speech: item.part_of_speech || "word",
        meaning_vi: item.meaning_vi,
        meaning_en: item.meaning_en,
        example_target: item.example_target || item.term,
        example_vi: item.example_vi || item.meaning_vi,
        level_tag: item.level_tag || "Core",
      });
      setSavedTerms((prev) => ({
        ...prev,
        [item.term]: res.status_message_vi,
      }));
    } catch (error) {
      console.error("Failed to save vocabulary to FSRS:", error);
    } finally {
      setSavingTerm(null);
    }
  };

  return (
    <div className="space-y-6 pb-12 antialiased">
      {/* Compact Editorial Page Header */}
      <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-5 py-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-md bg-[#F0FDF4] dark:bg-teal-950/50 border border-[#0F766E]/25 px-2.5 py-1 text-xs font-semibold text-[#0F766E] dark:text-teal-300">
              <Languages className="h-3.5 w-3.5" />
              Từ Điển Đa Ngữ & Dịch Câu Giọng Nói AI (Trung • Anh • Việt)
            </div>
            <h1 className="mt-1.5 text-xl font-bold text-slate-900 dark:text-white">
              Tra Từ Điển, Dịch Câu Đa Chiều & Luyện Đọc Theo Mẫu
            </h1>
            <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
              Nhập hoặc bấm Mic nói bất kỳ từ / câu Tiếng Trung, Tiếng Anh hay Tiếng Việt để dịch tức thì, nghe TTS trình duyệt và so khớp văn bản nhận diện.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              Ngôn ngữ nói vào Mic:
            </span>
            {(
              [
                { code: "zh-CN", label: "Nói Tiếng Trung" },
                { code: "en-US", label: "Nói Tiếng Anh" },
                { code: "vi-VN", label: "Nói Tiếng Việt" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.code}
                type="button"
                onClick={() => setMicInputLang(opt.code)}
                className={cn(
                  "rounded-lg px-3 py-1.5 text-xs font-semibold border transition",
                  micInputLang === opt.code
                    ? "bg-[#CCFBF1] dark:bg-teal-950/60 border-[#0F766E] text-[#0F766E] dark:text-teal-300"
                    : "bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:border-[#0F766E]"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* SECTION 1: SENTENCE & WORD TRANSLATOR WITH VOICE INPUT / OUTPUT */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Input + Voice Mic + Quick Samples */}
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor="translator-input"
                className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-teal-400"
              >
                1. Nhập hoặc Nói từ / câu cần dịch
              </label>
              <button
                type="button"
                onClick={() => {
                  setInputText("");
                  setTranslationResult(null);
                  setVoiceStatusMessage(null);
                }}
                className="text-xs font-semibold text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 transition"
              >
                Xóa nhanh
              </button>
            </div>

            <textarea
              id="translator-input"
              rows={4}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="Nhập từ vựng hoặc câu Tiếng Trung (漢字), Tiếng Anh hoặc Tiếng Việt cần dịch và nghe phát âm..."
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-[#FAF9F5] dark:bg-slate-950 p-3.5 text-base font-medium text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-[#0F766E] focus:outline-none"
            />

            {voiceStatusMessage && (
              <div className="rounded-lg border border-teal-200 dark:border-teal-900/50 bg-[#F0FDF4] dark:bg-teal-950/30 px-3 py-2 text-xs font-medium text-[#0F766E] dark:text-teal-300">
                {voiceStatusMessage}
              </div>
            )}

            {/* Action Buttons: Translate + Voice Input Mic + Listen Source */}
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                disabled={translating || !inputText.trim()}
                onClick={() => handleTranslate(inputText)}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-[#0F766E] hover:bg-[#0D655E] disabled:opacity-50 px-4 py-2.5 text-xs font-bold text-white transition"
              >
                {translating ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Đang dịch & phân tích...
                  </>
                ) : (
                  <>
                    <BookOpen className="h-4 w-4" />
                    Dịch & Phân Tích Ngay
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={handleToggleVoiceInput}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2.5 text-xs font-bold transition",
                  isRecordingInput
                    ? "border-rose-600 bg-rose-600 text-white"
                    : "border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white hover:border-[#0F766E] hover:text-[#0F766E]"
                )}
              >
                {isRecordingInput ? (
                  <>
                    <MicOff className="h-4 w-4" />
                    Đang nghe... (Bấm để dừng)
                  </>
                ) : (
                  <>
                    <Mic className="h-4 w-4 text-[#0F766E] dark:text-teal-400" />
                    Bấm Mic nói để dịch
                  </>
                )}
              </button>
            </div>

            {/* Sample Sentences */}
            <div className="pt-2 border-t border-stone-200/80 dark:border-slate-800">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
                Câu mẫu thử nhanh (Click để dịch & nghe nói):
              </p>
              <div className="flex flex-wrap gap-1.5">
                {SAMPLE_SENTENCES.map((sample, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => {
                      setInputText(sample.text);
                      handleTranslate(sample.text);
                    }}
                    className="rounded-lg border border-slate-200 dark:border-slate-800 bg-[#F8FAFC] dark:bg-slate-950 px-2.5 py-1.5 text-left text-xs font-medium text-slate-700 dark:text-slate-300 hover:border-[#0F766E] hover:text-[#0F766E] transition"
                  >
                    <span className="font-bold text-[#0F766E] dark:text-teal-400">
                      [{sample.label}]
                    </span>{" "}
                    {sample.text.length > 34
                      ? `${sample.text.slice(0, 34)}...`
                      : sample.text}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Interactive Shadowing & Transcript-Match Box */}
          {practicingTarget && (
            <div className="rounded-xl border-2 border-[#0F766E] bg-[#F0FDF4]/60 dark:bg-teal-950/20 p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-teal-300">
                  🎙️ Luyện Đọc Theo Mẫu (Transcript Match — không chấm âm học)
                </span>
                <button
                  type="button"
                  onClick={() => setPracticingTarget(null)}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-900 dark:hover:text-white"
                >
                  Đóng
                </button>
              </div>

              <p
                className={cn(
                  "font-bold text-slate-900 dark:text-white",
                  practicingTarget.lang === "zh" ? "font-hanzi text-xl" : "text-base"
                )}
              >
                {practicingTarget.text}
              </p>
              {practicingTarget.phonetic && (
                <p className="text-xs font-semibold text-[#0F766E] dark:text-teal-300">
                  {practicingTarget.phonetic}
                </p>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button
                  type="button"
                  onClick={() =>
                    speakNativeAudio(
                      practicingTarget.text,
                      practicingTarget.lang,
                      0.95
                    )
                  }
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-900 dark:text-white hover:border-[#0F766E]"
                >
                  <Volume2 className="h-3.5 w-3.5 text-[#0F766E]" />
                  Nghe mẫu (1.0x)
                </button>
                <button
                  type="button"
                  onClick={() =>
                    speakNativeAudio(
                      practicingTarget.text,
                      practicingTarget.lang,
                      0.75
                    )
                  }
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-900 dark:text-white hover:border-[#0F766E]"
                >
                  <Volume2 className="h-3.5 w-3.5 text-[#0F766E]" />
                  Nghe chậm (0.75x)
                </button>
                <button
                  type="button"
                  onClick={handleRecordPronunciationPractice}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-xs font-bold text-white transition",
                    isRecordingPractice
                      ? "bg-rose-600"
                      : "bg-[#0F766E] hover:bg-[#0D655E]"
                  )}
                >
                  <Mic className="h-3.5 w-3.5" />
                  {isRecordingPractice
                    ? "Đang thu âm... (Bấm để dừng)"
                    : "Bấm Mic đọc thử & So khớp chữ"}
                </button>
              </div>

              {practiceEvaluation && (
                <div className="mt-2 rounded-xl border border-teal-200 dark:border-teal-800 bg-white dark:bg-slate-900 p-3 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-bold text-slate-700 dark:text-slate-300">
                      Văn bản STT nhận diện: &ldquo;{practiceEvaluation.spokenText}&rdquo;
                    </span>
                    <span className="rounded-md bg-[#CCFBF1] dark:bg-teal-950 px-2 py-0.5 text-xs font-bold text-[#0F766E] dark:text-teal-300">
                      Độ khớp văn bản nhận diện (Transcript Match — không chấm phát âm âm học): {practiceEvaluation.score}%
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-400">
                    {practiceEvaluation.feedback}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Column: Multi-Language Translation Cards & Word-by-Word Breakdown */}
        <div className="lg:col-span-7 space-y-4">
          <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-teal-400">
                  2. Kết Quả Dịch Đa Chiều & Phát Âm Chuẩn Bản Xứ
                </span>
              </div>
              {translationResult && (
                <span className="rounded-md bg-slate-100 dark:bg-slate-800 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Ngôn ngữ gốc nhận diện:{" "}
                  {translationResult.detected_language === "zh"
                    ? "Tiếng Trung (中文)"
                    : translationResult.detected_language === "en"
                    ? "Tiếng Anh (English)"
                    : "Tiếng Việt"}
                </span>
              )}
            </div>

            {translating ? (
              <div className="flex items-center justify-center py-12 text-slate-600 dark:text-slate-400">
                <Loader2 className="mr-2 h-5 w-5 animate-spin text-[#0F766E]" />
                <span className="text-sm font-medium">
                  Đang dịch thuật và phân tích phiên âm...
                </span>
              </div>
            ) : translationResult ? (
              <div className="space-y-3.5">
                {/* Chinese Output Card */}
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-[#FAF9F5] dark:bg-slate-950 p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0F766E] dark:text-teal-400">
                      <span className="rounded bg-[#CCFBF1] dark:bg-teal-950 px-1.5 py-0.5 text-[11px] font-bold text-[#0F766E] dark:text-teal-300">
                        ZH
                      </span>
                      Tiếng Trung (Chữ Hán & Pinyin)
                    </span>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          speakNativeAudio(
                            translationResult.translation_zh,
                            "zh",
                            0.95
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs font-semibold text-slate-900 dark:text-white hover:border-[#0F766E] hover:text-[#0F766E] transition"
                      >
                        <Volume2 className="h-3.5 w-3.5 text-[#0F766E]" />
                        Nghe chuẩn (1x)
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          speakNativeAudio(
                            translationResult.translation_zh,
                            "zh",
                            0.72
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:border-[#0F766E] hover:text-[#0F766E] transition"
                      >
                        Nghe chậm (0.75x)
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          handleStartPronunciationPractice(
                            translationResult.translation_zh,
                            "zh",
                            translationResult.translation_zh_pinyin
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-md bg-[#0F766E] px-2.5 py-1 text-xs font-semibold text-white hover:bg-[#0D655E] transition"
                      >
                        <Mic className="h-3.5 w-3.5" />
                        Luyện nói câu này
                      </button>
                    </div>
                  </div>
                  <p className="text-xl font-bold text-slate-900 dark:text-white leading-relaxed">
                    {translationResult.translation_zh}
                  </p>
                  {translationResult.translation_zh_pinyin && (
                    <p className="text-sm font-medium text-[#0F766E] dark:text-teal-300">
                      {translationResult.translation_zh_pinyin}
                    </p>
                  )}
                </div>

                {/* English Output Card */}
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-[#FAF9F5] dark:bg-slate-950 p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-800 dark:text-slate-200">
                      <span className="rounded bg-slate-200 dark:bg-slate-800 px-1.5 py-0.5 text-[11px] font-bold text-slate-800 dark:text-slate-200">
                        EN
                      </span>
                      Tiếng Anh (English)
                    </span>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          speakNativeAudio(
                            translationResult.translation_en,
                            "en",
                            0.95
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs font-semibold text-slate-900 dark:text-white hover:border-[#0F766E] hover:text-[#0F766E] transition"
                      >
                        <Volume2 className="h-3.5 w-3.5 text-[#0F766E]" />
                        Nghe chuẩn (1x)
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          speakNativeAudio(
                            translationResult.translation_en,
                            "en",
                            0.72
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:border-[#0F766E] hover:text-[#0F766E] transition"
                      >
                        Nghe chậm (0.75x)
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          handleStartPronunciationPractice(
                            translationResult.translation_en,
                            "en",
                            translationResult.detected_language === "en"
                              ? translationResult.source_phonetic
                              : undefined
                          )
                        }
                        className="inline-flex items-center gap-1 rounded-md bg-[#0F766E] px-2.5 py-1 text-xs font-semibold text-white hover:bg-[#0D655E] transition"
                      >
                        <Mic className="h-3.5 w-3.5" />
                        Luyện nói câu này
                      </button>
                    </div>
                  </div>
                  <p className="text-base font-bold text-slate-900 dark:text-white leading-relaxed">
                    {translationResult.translation_en}
                  </p>
                  {translationResult.detected_language === "en" &&
                    translationResult.source_phonetic && (
                      <div>
                        <IpaBadge phonetic={translationResult.source_phonetic} size="sm" />
                      </div>
                    )}
                </div>

                {/* Vietnamese Meaning Card */}
                <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-[#F8FAFC] dark:bg-slate-900/80 p-4 space-y-1.5">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-slate-300">
                    <span className="rounded bg-amber-100 dark:bg-amber-950/60 px-1.5 py-0.5 text-[11px] font-bold text-amber-800 dark:text-amber-300">
                      VI
                    </span>
                    Nghĩa Tiếng Việt
                  </span>
                  <p className="text-base font-semibold text-slate-900 dark:text-white leading-relaxed">
                    {translationResult.translation_vi}
                  </p>
                </div>

                {/* Word-by-Word Breakdown */}
                {translationResult.word_breakdown.length > 0 && (
                  <div className="pt-2 space-y-2.5">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-400">
                      Từ vựng quan trọng bóc tách trong câu ({translationResult.word_breakdown.length} từ):
                    </h3>
                    <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                      {translationResult.word_breakdown.map((w, idx) => {
                        const isZhToken = /[\u4e00-\u9fff]/.test(w.token);
                        const tokenLang: LanguageCode = isZhToken ? "zh" : "en";
                        return (
                          <div
                            key={`${w.token}-${idx}`}
                            className="flex flex-col justify-between rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 p-3"
                          >
                            <div>
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <span className="text-base font-bold text-slate-900 dark:text-white">
                                    {w.token}
                                  </span>
                                  {w.sino_vietnamese && (
                                    <span className="ml-2 rounded bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 px-1.5 py-0.5 text-[11px] font-bold text-amber-800 dark:text-amber-300">
                                      Hán-Việt: {w.sino_vietnamese}
                                    </span>
                                  )}
                                </div>
                                <span className="rounded bg-stone-100 dark:bg-slate-800 px-2 py-0.5 text-[10px] font-bold text-slate-600 dark:text-slate-400">
                                  {w.level_tag}
                                </span>
                              </div>
                              <div className="mt-1">
                                {isZhToken ? (
                                  <span className="text-xs font-semibold text-[#0F766E] dark:text-teal-400">
                                    {w.phonetic}
                                  </span>
                                ) : (
                                  <IpaBadge phonetic={w.phonetic} size="sm" />
                                )}
                              </div>
                              <p className="mt-1.5 text-xs font-semibold text-slate-800 dark:text-slate-200">
                                • Nghĩa Việt: {w.meaning_vi}
                              </p>
                              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                                • English: {w.meaning_en}
                              </p>
                            </div>

                            <div className="mt-2.5 flex items-center gap-1.5 pt-2 border-t border-stone-100 dark:border-slate-800/80">
                              <button
                                type="button"
                                onClick={() =>
                                  speakNativeAudio(w.token, tokenLang, 0.9)
                                }
                                className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1 text-[11px] font-semibold text-slate-800 dark:text-slate-200 hover:border-[#0F766E] hover:text-[#0F766E]"
                              >
                                <Volume2 className="h-3 w-3 text-[#0F766E]" />
                                Nghe
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  handleStartPronunciationPractice(
                                    w.token,
                                    tokenLang,
                                    w.phonetic
                                  )
                                }
                                className="inline-flex items-center gap-1 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1 text-[11px] font-semibold text-slate-800 dark:text-slate-200 hover:border-[#0F766E] hover:text-[#0F766E]"
                              >
                                <Mic className="h-3 w-3 text-[#0F766E]" />
                                Tập nói
                              </button>
                              <button
                                type="button"
                                disabled={
                                  savingTerm === w.token ||
                                  Boolean(savedTerms[w.token])
                                }
                                onClick={() =>
                                  handleSaveToFSRS({
                                    language_code: tokenLang,
                                    term: w.token,
                                    phonetic: w.phonetic,
                                    sino_vietnamese: w.sino_vietnamese,
                                    part_of_speech: w.part_of_speech,
                                    meaning_vi: w.meaning_vi,
                                    meaning_en: w.meaning_en,
                                    level_tag: w.level_tag,
                                  })
                                }
                                className="ml-auto inline-flex items-center gap-1 rounded-md bg-[#F0FDF4] dark:bg-teal-950/60 border border-[#0F766E]/30 px-2 py-1 text-[11px] font-bold text-[#0F766E] dark:text-teal-300 hover:bg-[#CCFBF1]"
                              >
                                {savedTerms[w.token] ? (
                                  <>
                                    <CheckCircle2 className="h-3 w-3" />
                                    Đã lưu FSRS
                                  </>
                                ) : (
                                  <>
                                    <BookmarkPlus className="h-3 w-3" />
                                    Lưu FSRS
                                  </>
                                )}
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </div>
      </div>

      {/* SECTION 2: COMPREHENSIVE BILINGUAL DICTIONARY (HSK 3.0 & IELTS/TOEIC LEXICON) */}
      <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#0F766E]" />
              Từ Điển Chuyên Sâu Song Ngữ (HSK 1–9 • IELTS • TOEIC)
            </h2>
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Tra cứu nhanh theo chữ Hán, Pinyin, âm Hán-Việt, từ Tiếng Anh hoặc nghĩa Tiếng Việt kèm phát âm & câu ví dụ.
            </p>
          </div>

          {/* Language Filter Tabs */}
          <div className="flex items-center gap-1.5 rounded-lg bg-stone-100 dark:bg-slate-950 p-1 border border-stone-200 dark:border-slate-800">
            {(
              [
                { key: "all", label: "Tất cả (Trung + Anh)" },
                { key: "zh", label: "Từ điển Tiếng Trung (HSK)" },
                { key: "en", label: "Từ điển Tiếng Anh (IELTS/TOEIC)" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setDictFilterLang(tab.key)}
                className={cn(
                  "rounded-md px-3 py-1.5 text-xs font-semibold transition",
                  dictFilterLang === tab.key
                    ? "bg-[#0F766E] text-white"
                    : "text-slate-700 dark:text-slate-300 hover:text-slate-900"
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {/* Dictionary Search Input */}
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={dictQuery}
            onChange={(e) => setDictQuery(e.target.value)}
            placeholder="Nhập từ vựng cần tra (VD: 准备, zhǔnbèi, chuẩn bị, negotiate, sustainable, hợp đồng, kinh tế...)"
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-[#FAF9F5] dark:bg-slate-950 py-2.5 pl-10 pr-28 text-sm font-medium text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-[#0F766E] focus:outline-none"
          />
          {dictQuery && (
            <button
              type="button"
              onClick={() => setDictQuery("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md bg-slate-200/80 dark:bg-slate-800 px-2 py-1 text-xs font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-300"
            >
              Xóa
            </button>
          )}
        </div>

        {/* Dictionary Results Grid */}
        {loadingDict ? (
          <div className="flex items-center justify-center py-12 text-slate-600 dark:text-slate-400">
            <RefreshCw className="mr-2 h-4 w-4 animate-spin text-[#0F766E]" />
            <span className="text-xs font-semibold">Đang tải từ điển...</span>
          </div>
        ) : dictEntries.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-800 p-8 text-center space-y-2">
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">
              Không tìm thấy từ &ldquo;{dictQuery}&rdquo; trong kho từ điển tĩnh.
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Bạn có thể bấm nút bên dưới để dịch trực tiếp từ/câu này bằng AI kèm phát âm chuẩn!
            </p>
            <button
              type="button"
              onClick={() => {
                setInputText(dictQuery);
                handleTranslate(dictQuery);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-bold text-white hover:bg-[#0D655E]"
            >
              <BookOpen className="h-3.5 w-3.5" />
              Dịch & Phát âm &ldquo;{dictQuery}&rdquo; trên khung Dịch AI
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
            {dictEntries.map((entry) => (
              <div
                key={entry.id}
                className="flex flex-col justify-between rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F5]/70 dark:bg-slate-950 p-4 hover:border-[#0F766E]/60 transition"
              >
                <div className="space-y-2">
                  {/* Top row: Term + Badges */}
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-lg font-bold text-slate-900 dark:text-white">
                          {entry.term}
                        </span>
                        <span className="rounded bg-slate-200/80 dark:bg-slate-800 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-700 dark:text-slate-300">
                          {entry.part_of_speech}
                        </span>
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-2">
                        {entry.language_code === "zh" ? (
                          <span className="text-xs font-semibold text-[#0F766E] dark:text-teal-300">
                            {entry.phonetic}
                          </span>
                        ) : (
                          <IpaBadge phonetic={entry.phonetic} size="sm" />
                        )}
                        {entry.sino_vietnamese && (
                          <span className="rounded bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 px-1.5 py-0.5 text-[11px] font-bold text-amber-800 dark:text-amber-300">
                            Hán-Việt: {entry.sino_vietnamese}
                          </span>
                        )}
                      </div>
                    </div>

                    <span className="shrink-0 rounded-md bg-[#CCFBF1]/70 dark:bg-teal-950/60 border border-[#0F766E]/30 px-2 py-0.5 text-[10px] font-bold text-[#0F766E] dark:text-teal-300">
                      {entry.level_tag}
                    </span>
                  </div>

                  {/* Meanings */}
                  <div className="space-y-0.5 pt-1">
                    <p className="text-sm font-bold text-slate-900 dark:text-white">
                      Nghĩa Việt: {entry.meaning_vi}
                    </p>
                    <p className="text-xs font-medium text-slate-600 dark:text-slate-400">
                      English: {entry.meaning_en}
                    </p>
                  </div>

                  {/* Example Sentence */}
                  {entry.example_target && (
                    <div className="rounded-lg border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900 p-2.5 space-y-1">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-semibold text-slate-900 dark:text-white leading-snug">
                          VD: {entry.example_target}
                        </p>
                        <button
                          type="button"
                          onClick={() =>
                            speakNativeAudio(
                              entry.example_target,
                              entry.language_code,
                              0.92
                            )
                          }
                          title="Nghe câu ví dụ"
                          className="shrink-0 rounded p-1 text-[#0F766E] hover:bg-teal-50 dark:hover:bg-slate-800"
                        >
                          <Volume2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      {entry.example_phonetic && (
                        <p className="text-[11px] font-medium text-[#0F766E] dark:text-teal-400">
                          {entry.example_phonetic}
                        </p>
                      )}
                      {entry.example_vi && (
                        <p className="text-[11px] text-slate-600 dark:text-slate-400">
                          → {entry.example_vi}
                        </p>
                      )}
                    </div>
                  )}
                </div>

                {/* Action Footer */}
                <div className="mt-3 flex flex-wrap items-center gap-1.5 pt-2.5 border-t border-stone-200/80 dark:border-slate-800">
                  <button
                    type="button"
                    onClick={() =>
                      speakNativeAudio(entry.term, entry.language_code, 0.9)
                    }
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-slate-900 dark:text-white hover:border-[#0F766E] hover:text-[#0F766E] transition"
                  >
                    <Volume2 className="h-3.5 w-3.5 text-[#0F766E]" />
                    Phát âm
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      handleStartPronunciationPractice(
                        entry.term,
                        entry.language_code,
                        entry.phonetic
                      )
                    }
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-slate-900 dark:text-white hover:border-[#0F766E] hover:text-[#0F766E] transition"
                  >
                    <Mic className="h-3.5 w-3.5 text-[#0F766E]" />
                    Luyện nói
                  </button>
                  <button
                    type="button"
                    disabled={
                      savingTerm === entry.term ||
                      Boolean(savedTerms[entry.term])
                    }
                    onClick={() =>
                      handleSaveToFSRS({
                        language_code: entry.language_code,
                        term: entry.term,
                        phonetic: entry.phonetic,
                        sino_vietnamese: entry.sino_vietnamese,
                        part_of_speech: entry.part_of_speech,
                        meaning_vi: entry.meaning_vi,
                        meaning_en: entry.meaning_en,
                        example_target: entry.example_target,
                        example_vi: entry.example_vi,
                        level_tag: entry.level_tag,
                      })
                    }
                    className="ml-auto inline-flex items-center gap-1 rounded-lg bg-[#0F766E] hover:bg-[#0D655E] disabled:opacity-60 px-2.5 py-1.5 text-xs font-bold text-white transition"
                  >
                    {savedTerms[entry.term] ? (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Đã lưu
                      </>
                    ) : (
                      <>
                        <BookmarkPlus className="h-3.5 w-3.5" />
                        Lưu FSRS
                      </>
                    )}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
