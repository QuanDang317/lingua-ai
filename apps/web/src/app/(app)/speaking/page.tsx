"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BookmarkPlus,
  BrainCircuit,
  CheckCircle2,
  Clock,
  Eye,
  FileBarChart2,
  Loader2,
  Mic,
  MicOff,
  Play,
  PlusCircle,
  Radio,
  BookOpen,
  RefreshCw,
  Square,
  Volume2,
  Zap,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { apiClient, getAccessToken, WS_BASE_URL } from "@/lib/api";
import {
  ConversationMessageItem,
  LanguageCode,
  PostSessionDiagnosticReport,
  SuggestedVocabCard,
  TurnGrammarAndLexicalDiagnostic,
  TurnLatencyMetric,
  TurnPronunciationDiagnostic,
  TutorStudioState,
  VoiceScenarioPreset,
  VoiceSessionDetail,
  WsConnectionStatus,
} from "@/types";
import { cn, speakNativeAudio, stopNativeAudio } from "@/lib/utils";
import { IpaBadge } from "@/components/IpaBadge";
import { ErrorBanner } from "@/components/ErrorBanner";
import { GenerationMetaBadge } from "@/components/GenerationMetaBadge";

const WAVEFORM_BAR_COUNT = 28;
const IDLE_WAVEFORM_BARS = Array.from(
  { length: WAVEFORM_BAR_COUNT },
  (_, i) => 14 + (i % 3) * 4
);
const MAX_WS_RECONNECT_ATTEMPTS = 5;
const SPEECH_RMS_THRESHOLD = 0.025;

interface SpeechRecognitionAlternativeLike {
  transcript: string;
  confidence?: number;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: SpeechRecognitionResultLike;
  };
}

interface SpeechRecognitionErrorEventLike {
  error: string;
  message?: string;
}

interface BrowserSpeechRecognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort?: () => void;
}

function computePercentile(values: number[], percentile: number): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const idx = Math.min(
    sorted.length - 1,
    Math.max(0, Math.ceil((percentile / 100) * sorted.length) - 1)
  );
  return sorted[idx];
}

function mapMediaDevicesError(err: unknown): string {
  const name =
    err && typeof err === "object" && "name" in err
      ? String((err as { name: unknown }).name)
      : "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Quyền truy cập Micro bị từ chối (NotAllowedError). Hãy bật quyền Microphone cho trang web trong cài đặt trình duyệt rồi thử lại.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "Không tìm thấy thiết bị Microphone (NotFoundError). Vui lòng kết nối Micro hoặc chọn câu mẫu bên dưới.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "Microphone đang bận hoặc không thể đọc tín hiệu âm thanh.";
  }
  return err instanceof Error && err.message
    ? err.message
    : "Không thể truy cập Microphone của trình duyệt.";
}

function mapSpeechRecognitionError(code: string): string {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "Quyền nhận diện giọng nói / Microphone bị từ chối. Vui lòng cấp quyền Micro trong trình duyệt.";
    case "audio-capture":
      return "Không thu được tín hiệu âm thanh từ Microphone (audio-capture).";
    case "network":
      return "Lỗi mạng khi kết nối dịch vụ SpeechRecognition (pipeline hoạt động trực tuyến).";
    case "no-speech":
      return "Không phát hiện thấy lời nói. Hãy nói rõ hơn vào Micro và thử lại.";
    case "aborted":
      return "";
    default:
      return `Lỗi Web Speech Recognition (${code || "unknown"}).`;
  }
}

export default function AISpeakingStudioPage() {
  const { activeLanguage, refreshUser } = useApp();

  // Scenarios & Session State
  const [scenarios, setScenarios] = useState<VoiceScenarioPreset[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>("");
  const [speechSpeed, setSpeechSpeed] = useState<number>(1.0);
  const [session, setSession] = useState<VoiceSessionDetail | null>(null);
  const [messages, setMessages] = useState<ConversationMessageItem[]>([]);
  const [studioState, setStudioState] = useState<TutorStudioState>("idle");
  const [wsStatus, setWsStatus] = useState<WsConnectionStatus>("disconnected");
  const [wsReconnectAttempt, setWsReconnectAttempt] = useState<number>(0);

  // Latest Turn Diagnostics (4-Layer Feedback)
  const [latestPronDiag, setLatestPronDiag] =
    useState<TurnPronunciationDiagnostic | null>(null);
  const [latestGramDiag, setLatestGramDiag] =
    useState<TurnGrammarAndLexicalDiagnostic | null>(null);
  const [lastRecordedMistakeTag, setLastRecordedMistakeTag] = useState<
    string | null
  >(null);
  const [lastMeasuredAudioMs, setLastMeasuredAudioMs] = useState<number | null>(
    null
  );

  // Real-time STT & Telemetry HUD State
  const [livePartialTranscript, setLivePartialTranscript] = useState<string>("");
  const [micRmsLevel, setMicRmsLevel] = useState<number>(0);
  const [isSpeechDetected, setIsSpeechDetected] = useState<boolean>(false);
  const [turnLatencies, setTurnLatencies] = useState<TurnLatencyMetric[]>([]);
  const [voiceError, setVoiceError] = useState<{
    title: string;
    message: string;
  } | null>(null);

  // UI toggles
  const [showTranscript, setShowTranscript] = useState<boolean>(true);
  const [showPhonetic, setShowPhonetic] = useState<boolean>(true);
  const [showTranslationVi, setShowTranslationVi] = useState<boolean>(true);
  const [showMemoryPrompt, setShowMemoryPrompt] = useState<boolean>(false);

  // Cue Card Timer (60s prep for IELTS Part 2 / HSKK)
  const [prepCountdown, setPrepCountdown] = useState<number | null>(null);

  // Post-Session Report & FSRS Save state
  const [postReport, setPostReport] =
    useState<PostSessionDiagnosticReport | null>(null);
  const [loadingReport, setLoadingReport] = useState<boolean>(false);
  const [savedVocabTerms, setSavedVocabTerms] = useState<Record<string, string>>(
    {}
  );
  const [generatingNewSpeaking, setGeneratingNewSpeaking] = useState<boolean>(false);
  const [speakingGenError, setSpeakingGenError] = useState<string | null>(null);

  // Real AudioContext Waveform & Lifecycle Refs
  const [waveformBars, setWaveformBars] = useState<number[]>(IDLE_WAVEFORM_BARS);
  const wsRef = useRef<WebSocket | null>(null);
  const intentionalCloseRef = useRef<boolean>(false);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeSessionIdRef = useRef<string | null>(null);
  const activeLangRef = useRef<LanguageCode>(activeLanguage);
  const speechSpeedRef = useRef<number>(speechSpeed);

  const recognitionRef = useRef<BrowserSpeechRecognition | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const sourceNodeRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const micRafIdRef = useRef<number | null>(null);
  const lastAudioLevelSentAtRef = useRef<number>(0);
  const lastPartialSentAtRef = useRef<number>(0);
  const listenStartMsRef = useRef<number>(0);
  const isListeningActiveRef = useRef<boolean>(false);

  const pendingTurnTimingRef = useRef<{
    turnIndex: number;
    clientSentAtMs: number;
    perfSentAt: number;
  } | null>(null);
  const turnCounterRef = useRef<number>(0);
  const seenTurnMessageIdsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    activeLangRef.current = activeLanguage;
  }, [activeLanguage]);

  useEffect(() => {
    speechSpeedRef.current = speechSpeed;
  }, [speechSpeed]);

  const clearReconnectTimer = useCallback(() => {
    if (reconnectTimeoutRef.current !== null) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
  }, []);

  const cleanupAudioPipeline = useCallback(() => {
    isListeningActiveRef.current = false;

    if (micRafIdRef.current !== null) {
      cancelAnimationFrame(micRafIdRef.current);
      micRafIdRef.current = null;
    }

    if (recognitionRef.current) {
      const rec = recognitionRef.current;
      recognitionRef.current = null;
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try {
        rec.stop();
      } catch {
        // recognition may already be stopped
      }
    }

    if (sourceNodeRef.current) {
      try {
        sourceNodeRef.current.disconnect();
      } catch {
        // ignore disconnect errors
      }
      sourceNodeRef.current = null;
    }

    analyserRef.current = null;

    if (mediaStreamRef.current) {
      for (const track of mediaStreamRef.current.getTracks()) {
        try {
          track.stop();
        } catch {
          // ignore track stop errors
        }
      }
      mediaStreamRef.current = null;
    }

    if (audioContextRef.current) {
      const ctx = audioContextRef.current;
      audioContextRef.current = null;
      if (ctx.state !== "closed") {
        void ctx.close().catch(() => {});
      }
    }

    setMicRmsLevel(0);
    setIsSpeechDetected(false);
    setWaveformBars(IDLE_WAVEFORM_BARS);
  }, []);

  const speakWithLifecycle = useCallback(
    (
      text: string,
      lang: LanguageCode,
      rate: number,
      turnTiming?: { turnIndex: number; perfSentAt: number }
    ) => {
      setStudioState("speaking");
      speakNativeAudio(text, lang, {
        rate,
        onStart: () => {
          if (turnTiming) {
            const firstAudioMs = Math.max(
              1,
              Math.round(performance.now() - turnTiming.perfSentAt)
            );
            setTurnLatencies((prev) =>
              prev.map((m) =>
                m.turn_index === turnTiming.turnIndex
                  ? { ...m, first_audio_latency_ms: firstAudioMs }
                  : m
              )
            );
          }
        },
        onEnd: () => {
          setStudioState((curr) => (curr === "speaking" ? "idle" : curr));
        },
        onError: (errMsg) => {
          setStudioState((curr) => (curr === "speaking" ? "idle" : curr));
          setVoiceError({
            title: "Lỗi phát âm thanh trình duyệt (SpeechSynthesis)",
            message: errMsg,
          });
        },
      });
    },
    []
  );

  // Load scenarios when language changes
  useEffect(() => {
    let mounted = true;
    setPostReport(null);
    setLatestPronDiag(null);
    setLatestGramDiag(null);
    setTurnLatencies([]);
    setVoiceError(null);

    apiClient
      .listVoiceScenarios(activeLanguage)
      .then((list) => {
        if (!mounted) return;
        setScenarios(list);
        if (list.length > 0) {
          setSelectedScenarioId(list[0].scenario_id);
        }
      })
      .catch((err: unknown) => {
        if (!mounted) return;
        setVoiceError({
          title: "Không thể tải danh sách tình huống luyện nói",
          message:
            err instanceof Error && err.message
              ? err.message
              : "Lỗi kết nối máy chủ khi tải tình huống.",
        });
      });

    return () => {
      mounted = false;
    };
  }, [activeLanguage]);

  // Connect WebSocket with exponential backoff auto-reconnect (max 5 attempts)
  const connectVoiceWebSocket = useCallback(
    (convId: string, attempt = 0) => {
      clearReconnectTimer();

      if (wsRef.current) {
        intentionalCloseRef.current = true;
        wsRef.current.close();
        wsRef.current = null;
      }

      intentionalCloseRef.current = false;
      const token = getAccessToken();

      if (attempt > 0) {
        setWsStatus("reconnecting");
        setWsReconnectAttempt(attempt);
      }

      try {
        const ws = token
          ? new WebSocket(`${WS_BASE_URL}/voice/ws/${convId}`, ["bearer", token])
          : new WebSocket(`${WS_BASE_URL}/voice/ws/${convId}`);
        wsRef.current = ws;

        ws.onopen = () => {
          setWsStatus("connected");
          setWsReconnectAttempt(0);
        };

        ws.onmessage = (event) => {
          try {
            const payload = JSON.parse(event.data);
            if (payload.type === "server.state_change") {
              const nextState = payload.tutor_state as TutorStudioState;
              if (nextState !== "listening" || isListeningActiveRef.current) {
                setStudioState(nextState);
              }
            } else if (payload.type === "server.barge_in_ack") {
              if (!isListeningActiveRef.current) {
                setStudioState("idle");
              }
            } else if (
              payload.type === "server.partial_ack" ||
              payload.type === "server.vad_ack" ||
              payload.type === "pong"
            ) {
              return;
            } else if (
              payload.type === "server.error" ||
              payload.type === "error"
            ) {
              setStudioState("idle");
              pendingTurnTimingRef.current = null;
              setVoiceError({
                title: "Lỗi từ máy chủ Voice WebSocket",
                message:
                  String(payload.detail || payload.message || "") ||
                  "Không thể xử lý lượt nói qua WebSocket.",
              });
            } else if (
              payload.type === "server.tutor_reply" ||
              payload.type === "server.turn_result"
            ) {
              const userMsg = payload.user_message as ConversationMessageItem;
              const aiMsg = payload.assistant_message as ConversationMessageItem;
              const payloadSentAtMs =
                typeof payload.client_sent_at_ms === "number"
                  ? payload.client_sent_at_ms
                  : null;
              const llmLatencyMs: number | null =
                payload.turn_telemetry?.llm_latency_ms ??
                payload.llm_latency_ms ??
                (typeof aiMsg?.generation_meta?.latency_ms === "number"
                  ? aiMsg.generation_meta.latency_ms
                  : null);

              const alreadyHandled = Boolean(
                aiMsg?.id && seenTurnMessageIdsRef.current.has(aiMsg.id)
              );
              if (aiMsg?.id) {
                seenTurnMessageIdsRef.current.add(aiMsg.id);
              }

              if (!alreadyHandled && userMsg && aiMsg) {
                setMessages((prev) => {
                  if (prev.some((m) => m.id === aiMsg.id || m.id === userMsg.id)) {
                    return prev;
                  }
                  return [...prev, userMsg, aiMsg];
                });
              }

              const pending = pendingTurnTimingRef.current;
              const matchesPending =
                pending !== null &&
                (payloadSentAtMs === null ||
                  payloadSentAtMs === pending.clientSentAtMs);

              if (!alreadyHandled && matchesPending && pending) {
                pendingTurnTimingRef.current = null;
                const rttMs = Math.max(
                  1,
                  Math.round(performance.now() - pending.perfSentAt)
                );
                setTurnLatencies((prev) => [
                  ...prev,
                  {
                    turn_index: pending.turnIndex,
                    client_sent_at_ms: pending.clientSentAtMs,
                    turn_rtt_ms: rttMs,
                    llm_latency_ms: llmLatencyMs,
                    first_audio_latency_ms: null,
                  },
                ]);

                if (aiMsg) {
                  speakWithLifecycle(
                    aiMsg.transcript_text,
                    activeLangRef.current,
                    speechSpeedRef.current,
                    {
                      turnIndex: pending.turnIndex,
                      perfSentAt: pending.perfSentAt,
                    }
                  );
                }
              } else if (
                alreadyHandled &&
                llmLatencyMs !== null &&
                payloadSentAtMs !== null
              ) {
                setTurnLatencies((prev) =>
                  prev.map((m) =>
                    m.client_sent_at_ms === payloadSentAtMs
                      ? { ...m, llm_latency_ms: llmLatencyMs }
                      : m
                  )
                );
              } else if (
                !alreadyHandled &&
                pending === null &&
                payloadSentAtMs === null &&
                aiMsg
              ) {
                speakWithLifecycle(
                  aiMsg.transcript_text,
                  activeLangRef.current,
                  speechSpeedRef.current
                );
              }

              if (payload.type === "server.turn_result") {
                if (payload.pronunciation_diagnostic) {
                  setLatestPronDiag(
                    payload.pronunciation_diagnostic as TurnPronunciationDiagnostic
                  );
                }
                if (payload.grammar_diagnostic) {
                  setLatestGramDiag(
                    payload.grammar_diagnostic as TurnGrammarAndLexicalDiagnostic
                  );
                }
                if (payload.recorded_mistake_tag !== undefined) {
                  setLastRecordedMistakeTag(
                    payload.recorded_mistake_tag || null
                  );
                }
                if (!alreadyHandled) {
                  void refreshUser();
                }
              }
            } else if (payload.type === "server.turn_diagnostic") {
              setLatestPronDiag(
                payload.pronunciation_diagnostic as TurnPronunciationDiagnostic
              );
              setLatestGramDiag(
                payload.grammar_diagnostic as TurnGrammarAndLexicalDiagnostic
              );
              setLastRecordedMistakeTag(payload.recorded_mistake_tag || null);
              void refreshUser();
            }
          } catch (parseErr) {
            setVoiceError({
              title: "Dữ liệu WebSocket không hợp lệ",
              message:
                parseErr instanceof Error
                  ? parseErr.message
                  : "Không thể giải mã phản hồi từ máy chủ.",
            });
          }
        };

        ws.onerror = () => {
          // Browser fires onclose immediately after onerror; reconnect handled in onclose
        };

        ws.onclose = () => {
          if (wsRef.current === ws) {
            wsRef.current = null;
          }
          if (
            intentionalCloseRef.current ||
            activeSessionIdRef.current !== convId
          ) {
            setWsStatus("disconnected");
            return;
          }

          if (attempt < MAX_WS_RECONNECT_ATTEMPTS) {
            const nextAttempt = attempt + 1;
            const delayMs = Math.min(16000, 1000 * Math.pow(2, attempt));
            setWsStatus("reconnecting");
            setWsReconnectAttempt(nextAttempt);
            reconnectTimeoutRef.current = setTimeout(() => {
              if (
                !intentionalCloseRef.current &&
                activeSessionIdRef.current === convId
              ) {
                connectVoiceWebSocket(convId, nextAttempt);
              }
            }, delayMs);
          } else {
            setWsStatus("disconnected");
            setWsReconnectAttempt(MAX_WS_RECONNECT_ATTEMPTS);
            setVoiceError({
              title: "Mất kết nối WebSocket (REST fallback đang bật)",
              message:
                "Đã thử kết nối lại 5 lần không thành công. Bạn vẫn có thể tiếp tục nói qua REST API hoặc nhấn Reconnect.",
            });
          }
        };
      } catch (connErr) {
        setWsStatus("disconnected");
        setVoiceError({
          title: "Không thể khởi tạo WebSocket",
          message:
            connErr instanceof Error
              ? connErr.message
              : "Lỗi kết nối WebSocket; hệ thống sẽ dùng REST fallback.",
        });
      }
    },
    [clearReconnectTimer, refreshUser, speakWithLifecycle]
  );

  const handleManualReconnect = () => {
    if (!session) return;
    setVoiceError(null);
    setWsReconnectAttempt(0);
    setWsStatus("reconnecting");
    connectVoiceWebSocket(session.conversation_id, 0);
  };

  // Start or restart session when scenario changes
  const handleStartNewSession = useCallback(
    async (
      scenarioIdOverride?: string,
      scenarioOverride?: VoiceScenarioPreset
    ) => {
      const targetId = scenarioIdOverride || selectedScenarioId;
      const preset =
        scenarioOverride ||
        scenarios.find((s) => s.scenario_id === targetId) ||
        scenarios[0];
      if (!preset) return;

      cleanupAudioPipeline();
      stopNativeAudio();
      clearReconnectTimer();
      setPostReport(null);
      setLatestPronDiag(null);
      setLatestGramDiag(null);
      setLastRecordedMistakeTag(null);
      setLastMeasuredAudioMs(null);
      setLivePartialTranscript("");
      setTurnLatencies([]);
      setVoiceError(null);
      turnCounterRef.current = 0;
      pendingTurnTimingRef.current = null;
      seenTurnMessageIdsRef.current.clear();
      setStudioState("processing");

      try {
        const created = await apiClient.startVoiceSession({
          language_code: activeLanguage,
          mode: preset.mode,
          scenario_id: preset.scenario_id,
          speech_speed: speechSpeed,
        });
        activeSessionIdRef.current = created.conversation_id;
        setSession(created);
        setMessages(created.messages);

        if (created.messages.length > 0) {
          speakWithLifecycle(
            created.messages[0].transcript_text,
            activeLanguage,
            speechSpeed
          );
        } else {
          setStudioState("idle");
        }

        connectVoiceWebSocket(created.conversation_id, 0);
      } catch (err: unknown) {
        setStudioState("idle");
        setSpeakingGenError(
          err instanceof Error && err.message
            ? err.message
            : "Không thể khởi tạo phiên luyện nói."
        );
      }
    },
    [
      activeLanguage,
      cleanupAudioPipeline,
      clearReconnectTimer,
      connectVoiceWebSocket,
      scenarios,
      selectedScenarioId,
      speakWithLifecycle,
      speechSpeed,
    ]
  );

  const handleGenerateNewSpeakingPractice = async () => {
    setGeneratingNewSpeaking(true);
    setSpeakingGenError(null);
    cleanupAudioPipeline();
    stopNativeAudio();
    try {
      const existingIds = scenarios.map((s) => s.scenario_id);
      const newScenario = await apiClient.generateSpeakingScenario({
        language_code: activeLanguage,
        exclude_ids: existingIds,
      });
      const prevSelectedId = selectedScenarioId;
      setScenarios((prev) => [
        newScenario,
        ...prev.filter((s) => s.scenario_id !== newScenario.scenario_id),
      ]);
      setSelectedScenarioId(newScenario.scenario_id);
      if (prevSelectedId === newScenario.scenario_id) {
        await handleStartNewSession(newScenario.scenario_id, newScenario);
      }
    } catch (err: unknown) {
      setSpeakingGenError(
        err instanceof Error && err.message
          ? err.message
          : "Không thể tạo chủ đề luyện nói mới lúc này. Vui lòng thử lại."
      );
    } finally {
      setGeneratingNewSpeaking(false);
    }
  };

  useEffect(() => {
    if (scenarios.length > 0 && selectedScenarioId) {
      void handleStartNewSession(selectedScenarioId);
    }
    return () => {
      cleanupAudioPipeline();
      stopNativeAudio();
      clearReconnectTimer();
      activeSessionIdRef.current = null;
      if (wsRef.current) {
        intentionalCloseRef.current = true;
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [selectedScenarioId, scenarios.length]); // eslint-disable-line react-hooks/exhaustive-deps

  // Deterministic waveform animation only for non-mic states (speaking/processing);
  // listening state renders live AudioContext AnalyserNode samples directly.
  useEffect(() => {
    if (studioState === "listening") {
      return;
    }
    if (studioState === "idle") {
      setWaveformBars(IDLE_WAVEFORM_BARS);
      return;
    }

    let rafId = 0;
    let lastUpdate = 0;
    const renderNonMicWave = (now: number) => {
      if (now - lastUpdate >= 60) {
        lastUpdate = now;
        setWaveformBars(
          Array.from({ length: WAVEFORM_BAR_COUNT }, (_, i) =>
            studioState === "speaking"
              ? Math.round(38 + Math.sin(now / 130 + i * 0.45) * 26)
              : Math.round(22 + Math.sin(now / 220 + i * 0.35) * 8)
          )
        );
      }
      rafId = requestAnimationFrame(renderNonMicWave);
    };
    rafId = requestAnimationFrame(renderNonMicWave);
    return () => cancelAnimationFrame(rafId);
  }, [studioState]);

  // Cue Card Countdown Timer
  useEffect(() => {
    if (prepCountdown === null || prepCountdown <= 0) return;
    const t = setInterval(() => {
      setPrepCountdown((v) => (v && v > 0 ? v - 1 : 0));
    }, 1000);
    return () => clearInterval(t);
  }, [prepCountdown]);

  // Send spoken turn via WebSocket (or REST fallback) with real duration & latency tracking
  const submitSpokenUtterance = async (
    spokenText: string,
    measuredDurationMs?: number
  ) => {
    const trimmed = spokenText.trim();
    if (!session || !trimmed) return;

    const audioDurationMs =
      typeof measuredDurationMs === "number"
        ? Math.max(300, Math.round(measuredDurationMs))
        : Math.max(800, Math.min(12000, trimmed.length * 80));

    setLastMeasuredAudioMs(audioDurationMs);
    setVoiceError(null);

    const turnIndex = ++turnCounterRef.current;
    const clientSentAtMs = Date.now();
    const perfSentAt = performance.now();

    // If WebSocket is open, stream via real-time gateway
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      pendingTurnTimingRef.current = { turnIndex, clientSentAtMs, perfSentAt };
      setStudioState("processing");
      wsRef.current.send(
        JSON.stringify({
          type: "client.utterance",
          spoken_text: trimmed,
          audio_duration_ms: audioDurationMs,
          speech_speed: speechSpeed,
          client_sent_at_ms: clientSentAtMs,
        })
      );
      return;
    }

    // Resilient REST Dual-Path Execution
    setStudioState("processing");
    try {
      const res = await apiClient.processVoiceTurn(session.conversation_id, {
        spoken_text: trimmed,
        audio_duration_ms: audioDurationMs,
        speech_speed: speechSpeed,
      });
      const rttMs = Math.max(1, Math.round(performance.now() - perfSentAt));
      const llmLatencyMs =
        res.turn_telemetry?.llm_latency_ms ??
        res.llm_latency_ms ??
        (typeof res.assistant_message?.generation_meta?.latency_ms === "number"
          ? res.assistant_message.generation_meta.latency_ms
          : null);

      setTurnLatencies((prev) => [
        ...prev,
        {
          turn_index: turnIndex,
          client_sent_at_ms: clientSentAtMs,
          turn_rtt_ms: rttMs,
          llm_latency_ms: llmLatencyMs,
          first_audio_latency_ms: null,
        },
      ]);

      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setLatestPronDiag(res.pronunciation_diagnostic);
      setLatestGramDiag(res.grammar_diagnostic);
      setLastRecordedMistakeTag(res.recorded_mistake_tag || null);

      speakWithLifecycle(
        res.assistant_message.transcript_text,
        activeLanguage,
        speechSpeed,
        { turnIndex, perfSentAt }
      );
      await refreshUser();
    } catch (err: unknown) {
      setStudioState("idle");
      setVoiceError({
        title: "Không thể gửi lượt hội thoại (REST fallback)",
        message:
          err instanceof Error && err.message
            ? err.message
            : "Lỗi mạng khi gửi lượt nói tới máy chủ.",
      });
    }
  };

  // Start real browser Mic (AudioContext RMS VAD + SpeechRecognition interimResults=true)
  const startListening = async () => {
    setVoiceError(null);
    setLivePartialTranscript("");

    if (typeof window === "undefined") return;

    const win = window as unknown as {
      SpeechRecognition?: new () => BrowserSpeechRecognition;
      webkitSpeechRecognition?: new () => BrowserSpeechRecognition;
      AudioContext?: typeof AudioContext;
      webkitAudioContext?: typeof AudioContext;
    };

    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (typeof SpeechRec !== "function") {
      setStudioState("idle");
      setVoiceError({
        title: "Trình duyệt chưa hỗ trợ Web Speech Recognition",
        message:
          "Tính năng nhận diện giọng nói trực tuyến yêu cầu trình duyệt hỗ trợ SpeechRecognition (như Chrome hoặc Edge). Bạn vẫn có thể chọn câu mẫu bên dưới.",
      });
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setStudioState("idle");
      setVoiceError({
        title: "Trình duyệt không hỗ trợ thu âm Microphone",
        message:
          "navigator.mediaDevices.getUserMedia không khả dụng trong ngữ cảnh này (cần HTTPS hoặc localhost).",
      });
      return;
    }

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err: unknown) {
      cleanupAudioPipeline();
      setStudioState("idle");
      setVoiceError({
        title: "Không thể truy cập Microphone",
        message: mapMediaDevicesError(err),
      });
      return;
    }

    try {
      const AudioCtx = win.AudioContext || win.webkitAudioContext;
      if (!AudioCtx) {
        throw new Error("AudioContext không được trình duyệt hỗ trợ.");
      }
      const audioCtx = new AudioCtx();
      if (audioCtx.state === "suspended") {
        await audioCtx.resume();
      }
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.65;
      source.connect(analyser);

      mediaStreamRef.current = stream;
      audioContextRef.current = audioCtx;
      sourceNodeRef.current = source;
      analyserRef.current = analyser;

      const rec = new SpeechRec();
      rec.lang = activeLanguage === "zh" ? "zh-CN" : "en-US";
      rec.continuous = false;
      rec.interimResults = true;
      rec.maxAlternatives = 1;

      listenStartMsRef.current = Date.now();
      isListeningActiveRef.current = true;
      setStudioState("listening");

      const timeData = new Uint8Array(analyser.fftSize);
      const step = Math.max(1, Math.floor(timeData.length / WAVEFORM_BAR_COUNT));

      const pumpAudioMetrics = (now: number) => {
        if (!isListeningActiveRef.current || !analyserRef.current) return;
        analyserRef.current.getByteTimeDomainData(timeData);

        let sumSq = 0;
        for (let i = 0; i < timeData.length; i += 1) {
          const centered = (timeData[i] - 128) / 128;
          sumSq += centered * centered;
        }
        const rms = Math.sqrt(sumSq / timeData.length);
        const isSpeech = rms >= SPEECH_RMS_THRESHOLD;

        const nextBars = Array.from({ length: WAVEFORM_BAR_COUNT }, (_, bIdx) => {
          const sampleIdx = Math.min(timeData.length - 1, bIdx * step);
          const amp = Math.abs(timeData[sampleIdx] - 128) / 128;
          const blended = amp * 0.65 + rms * 1.6;
          return Math.min(98, Math.max(10, Math.round(10 + blended * 210)));
        });
        setWaveformBars(nextBars);

        if (now - lastAudioLevelSentAtRef.current >= 150) {
          lastAudioLevelSentAtRef.current = now;
          setMicRmsLevel(rms);
          setIsSpeechDetected(isSpeech);
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(
              JSON.stringify({
                type: "client.audio_level",
                rms_level: Number(rms.toFixed(4)),
                is_speech: isSpeech,
              })
            );
          }
        }

        micRafIdRef.current = requestAnimationFrame(pumpAudioMetrics);
      };
      micRafIdRef.current = requestAnimationFrame(pumpAudioMetrics);

      rec.onresult = (event) => {
        let finalText = "";
        let interimText = "";
        for (let i = 0; i < event.results.length; i += 1) {
          const res = event.results[i];
          const chunk = res?.[0]?.transcript ?? "";
          if (res.isFinal) {
            finalText += chunk;
          } else {
            interimText += chunk;
          }
        }

        const combined = `${finalText} ${interimText}`.trim();
        setLivePartialTranscript(combined);

        const now = Date.now();
        if (
          !finalText.trim() &&
          combined &&
          now - lastPartialSentAtRef.current >= 120
        ) {
          lastPartialSentAtRef.current = now;
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(
              JSON.stringify({
                type: "client.partial_transcript",
                text: combined,
                is_final: false,
              })
            );
          }
        }

        if (finalText.trim()) {
          const measuredDurationMs = Math.max(
            300,
            Date.now() - listenStartMsRef.current
          );
          cleanupAudioPipeline();
          setLivePartialTranscript("");
          void submitSpokenUtterance(finalText.trim(), measuredDurationMs);
        }
      };

      rec.onerror = (event) => {
        const msg = mapSpeechRecognitionError(event.error);
        cleanupAudioPipeline();
        setStudioState("idle");
        if (msg) {
          setVoiceError({
            title: "Lỗi nhận diện giọng nói (SpeechRecognition)",
            message: msg,
          });
        }
      };

      rec.onend = () => {
        if (isListeningActiveRef.current) {
          cleanupAudioPipeline();
          setStudioState("idle");
        }
      };

      recognitionRef.current = rec;
      rec.start();
    } catch (err: unknown) {
      for (const track of stream.getTracks()) {
        track.stop();
      }
      cleanupAudioPipeline();
      setStudioState("idle");
      setVoiceError({
        title: "Không thể khởi chạy thu âm trực tiếp",
        message:
          err instanceof Error && err.message
            ? err.message
            : "Lỗi khởi tạo AudioContext / SpeechRecognition.",
      });
    }
  };

  // Real Interruption (Barge-In): cancels SpeechSynthesis immediately & notifies WS
  const handleBargeInInterrupt = (andStartListening = false) => {
    stopNativeAudio();
    pendingTurnTimingRef.current = null;
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: "client.barge_in",
          client_sent_at_ms: Date.now(),
        })
      );
    }
    setStudioState("idle");
    if (andStartListening) {
      void startListening();
    }
  };

  // Browser Microphone Toggle (Web Speech API + AudioContext RMS VAD)
  const handleToggleMicrophone = () => {
    if (studioState === "speaking") {
      handleBargeInInterrupt(true);
      return;
    }

    if (studioState === "listening") {
      cleanupAudioPipeline();
      setStudioState("idle");
      return;
    }

    if (studioState === "processing") {
      return;
    }

    void startListening();
  };

  // Complete Session & Open Post-Session Diagnostic Report
  const handleFinishAndGenerateReport = async () => {
    if (!session) return;
    cleanupAudioPipeline();
    stopNativeAudio();
    setLoadingReport(true);
    setStudioState("idle");
    try {
      const rep = await apiClient.completeVoiceSession(session.conversation_id);
      setPostReport(rep);
    } catch (err: unknown) {
      setVoiceError({
        title: "Không thể tạo báo cáo tổng kết phiên nói",
        message:
          err instanceof Error && err.message
            ? err.message
            : "Lỗi kết nối khi hoàn tất phiên luyện nói.",
      });
    } finally {
      setLoadingReport(false);
    }
  };

  const handleSaveSuggestedVocab = async (card: SuggestedVocabCard) => {
    try {
      const res = await apiClient.saveVoiceVocabToFSRS(activeLanguage, card);
      setSavedVocabTerms((prev) => ({
        ...prev,
        [card.term]: res.status_message_vi,
      }));
    } catch (err) {
      alert((err as Error).message);
    }
  };

  const stateBadgeConfig: Record<
    TutorStudioState,
    { label: string; descVi: string; classes: string }
  > = {
    idle: {
      label: "1. IDLE / READY",
      descVi: "Sẵn sàng lắng nghe • Nhấn Mic (trực tuyến) hoặc chọn câu nói mẫu",
      classes:
        "bg-stone-100 text-slate-800 border-stone-300 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700",
    },
    listening: {
      label: "2. USER SPEAKING (BROWSER STT + RMS VAD)",
      descVi: "Đang thu âm & nhận diện giọng nói trực tuyến qua Web Speech API...",
      classes:
        "bg-rose-50 text-rose-800 border-rose-300 dark:bg-rose-500/20 dark:text-rose-300 dark:border-rose-400/50 animate-pulse",
    },
    processing: {
      label: "3. PROCESSING (GEMINI TUTOR)",
      descVi: "Đang xử lý hội thoại, sửa ngữ pháp & gợi ý diễn đạt qua Gemini API...",
      classes:
        "bg-amber-50 text-amber-800 border-amber-300 dark:bg-amber-500/20 dark:text-amber-300 dark:border-amber-400/50",
    },
    speaking: {
      label: "4. AI SPEAKING (BARGE-IN ENABLED)",
      descVi: "Trình duyệt đang đọc phản hồi (SpeechSynthesis) • Nhấn Ngắt lời bất cứ lúc nào",
      classes:
        "bg-emerald-50 text-emerald-800 border-emerald-300 dark:bg-emerald-500/20 dark:text-emerald-300 dark:border-emerald-400/50",
    },
  };

  const currentBadge = stateBadgeConfig[studioState];
  const selectedScenario =
    scenarios.find((s) => s.scenario_id === selectedScenarioId) || null;

  const latestTurnMetric =
    turnLatencies.length > 0 ? turnLatencies[turnLatencies.length - 1] : null;
  const rttValues = turnLatencies.map((t) => t.turn_rtt_ms);
  const firstAudioValues = turnLatencies
    .map((t) => t.first_audio_latency_ms)
    .filter((v): v is number => typeof v === "number");
  const llmValues = turnLatencies
    .map((t) => t.llm_latency_ms)
    .filter((v): v is number => typeof v === "number");
  const rttP50 = computePercentile(rttValues, 50);
  const rttP95 = computePercentile(rttValues, 95);
  const firstAudioP50 = computePercentile(firstAudioValues, 50);
  const firstAudioP95 = computePercentile(firstAudioValues, 95);
  const llmP50 = computePercentile(llmValues, 50);

  return (
    <div className="space-y-6 pb-16">
      {/* Top Scenario & Mode Control Bar */}
      <section className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 sm:p-6 shadow-none">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-stone-200 dark:border-slate-800 pb-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex items-center gap-2 rounded-md border border-teal-600/25 bg-teal-50 dark:bg-teal-950/40 px-2.5 py-0.5 text-xs font-semibold text-[#0F766E] dark:text-teal-400">
                <Radio className="h-3.5 w-3.5 text-[#0F766E] dark:text-teal-400" />
                <span>Voice Studio trực tuyến (Web Speech + Gemini)</span>
              </div>
              <div className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:text-amber-300">
                <span>Pronunciation Assessment: UNSUPPORTED (No Acoustic Model)</span>
              </div>
            </div>
            <h1 className="mt-2 text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {activeLanguage === "zh"
                ? "Luyện nói phản xạ Tiếng Trung cùng AI"
                : "Luyện nói phản xạ Tiếng Anh cùng AI"}
            </h1>
            <p className="mt-1 text-xs sm:text-sm text-stone-600 dark:text-slate-400">
              {activeLanguage === "zh"
                ? "Thực hành đối thoại tiếng Trung trực tuyến theo tình huống thực tế với sửa lỗi ngữ pháp, diễn đạt tự nhiên và phát âm qua trình duyệt."
                : "Thực hành đối thoại tiếng Anh trực tuyến theo tình huống thực tế với sửa lỗi ngữ pháp và gợi ý diễn đạt tự nhiên từ AI."}
            </p>
          </div>

          {/* Connection Status & Mistake Badge */}
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-semibold border",
                wsStatus === "connected"
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                  : wsStatus === "reconnecting"
                    ? "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                    : "border-stone-300 dark:border-slate-700 bg-stone-50 dark:bg-slate-950 text-stone-700 dark:text-slate-300"
              )}
            >
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  wsStatus === "connected"
                    ? "bg-emerald-500 animate-pulse"
                    : wsStatus === "reconnecting"
                      ? "bg-amber-500 animate-pulse"
                      : "bg-stone-400"
                )}
              />
              {wsStatus === "connected"
                ? "Connected"
                : wsStatus === "reconnecting"
                  ? `Reconnecting (attempt ${wsReconnectAttempt}/${MAX_WS_RECONNECT_ATTEMPTS})...`
                  : "Disconnected - REST fallback"}
            </span>

            {wsStatus !== "connected" && session && (
              <button
                type="button"
                onClick={handleManualReconnect}
                className="inline-flex items-center gap-1 rounded-md border border-[#0F766E]/40 bg-teal-50 dark:bg-teal-950/50 px-2.5 py-1 text-xs font-bold text-[#0F766E] dark:text-teal-300 hover:bg-teal-100 dark:hover:bg-teal-950 transition"
              >
                <RefreshCw className="h-3 w-3" />
                <span>Reconnect</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => setShowMemoryPrompt((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-semibold text-amber-700 dark:text-amber-400 hover:bg-amber-500/20 transition"
            >
              <BrainCircuit className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" />
              <span>
                Lỗi cần chú ý ({session?.injected_mistake_ids.length ?? 0})
              </span>
            </button>
          </div>
        </div>

        {/* Mode, Scenario & Speed Controls */}
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-12">
          <div className="md:col-span-7">
            <div className="flex items-center justify-between">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Chọn tình huống giao tiếp:
              </label>
              <button
                type="button"
                disabled={generatingNewSpeaking}
                onClick={handleGenerateNewSpeakingPractice}
                className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0F766E] dark:text-teal-400 hover:underline disabled:opacity-50"
                title="Tạo chủ đề luyện nói mới"
              >
                {generatingNewSpeaking ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="w-3.5 h-3.5" />
                )}
                <span>{generatingNewSpeaking ? "Đang tạo..." : "Luyện nói tiếp (New Topic)"}</span>
              </button>
            </div>
            <select
              value={selectedScenarioId}
              onChange={(e) => setSelectedScenarioId(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-stone-200 dark:border-slate-800 bg-stone-50/50 dark:bg-slate-950 px-3.5 py-2 text-xs font-semibold text-slate-900 dark:text-slate-100 focus:border-[#0F766E] focus:outline-none focus:ring-1 focus:ring-[#0F766E]"
            >
              {scenarios.map((s) => (
                <option key={s.scenario_id} value={s.scenario_id}>
                  [{s.mode_label}] {s.title} ({s.target_level})
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Tốc độ giọng nói AI ({speechSpeed}x):
            </label>
            <div className="mt-1.5 flex items-center gap-1.5">
              {[0.75, 0.9, 1.0, 1.15, 1.25].map((spd) => (
                <button
                  key={spd}
                  type="button"
                  onClick={() => setSpeechSpeed(spd)}
                  className={cn(
                    "flex-1 rounded-md border py-1.5 text-xs font-bold transition",
                    speechSpeed === spd
                      ? "border-[#0F766E] bg-[#0F766E] text-white shadow-none"
                      : "border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950/60 text-slate-600 dark:text-slate-400 hover:border-stone-300 hover:text-slate-800 dark:hover:text-slate-200"
                  )}
                >
                  {spd}x
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-end md:col-span-2">
            <button
              type="button"
              onClick={() => void handleStartNewSession()}
              className="w-full rounded-md border border-stone-200 dark:border-slate-700 bg-stone-50 hover:bg-stone-100 dark:bg-slate-800/80 py-2 text-xs font-bold text-slate-700 dark:text-slate-200 transition"
            >
              Làm mới Phiên
            </button>
          </div>
        </div>

        {/* Active Mistake Memory Injection Inspector Drawer */}
        {showMemoryPrompt && session && (
          <div className="mt-4 rounded-xl border border-amber-300 dark:border-amber-500/30 bg-amber-50 dark:bg-amber-950/30 p-4 text-xs text-amber-900 dark:text-amber-200">
            <div className="font-bold uppercase tracking-wider text-amber-800 dark:text-amber-300">
              🧠 Active Mistake Injection:
            </div>
            <pre className="mt-2 whitespace-pre-wrap rounded-lg border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-950/90 p-3 font-mono text-[11px] text-slate-800 dark:text-slate-300">
              {session.active_memory_prompt}
            </pre>
          </div>
        )}
      </section>

      {voiceError && (
        <ErrorBanner
          title={voiceError.title}
          message={voiceError.message}
          onRetry={() => setVoiceError(null)}
          retryLabel="Đóng thông báo"
        />
      )}

      {speakingGenError && (
        <ErrorBanner
          title="Không thể tạo chủ đề luyện nói mới (AI)"
          message={speakingGenError}
          onRetry={() => void handleGenerateNewSpeakingPractice()}
        />
      )}

      {/* Main Studio Grid: Left (Avatar + Waveform + Controls + Cue Card) | Right (Live Transcript + Path B Diagnostics) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left 6 cols: Voice Studio Stage */}
        <div className="space-y-6 lg:col-span-6">
          <div className="relative overflow-hidden rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-slate-900 dark:text-white shadow-none">
            {/* 4-State Status Pill */}
            <div className="flex flex-col items-center text-center">
              <div
                className={cn(
                  "inline-flex items-center gap-2 rounded-md border px-4 py-1.5 text-xs font-extrabold tracking-wide",
                  currentBadge.classes
                )}
              >
                <span className="h-2 w-2 rounded-full bg-current" />
                <span>{currentBadge.label}</span>
              </div>
              <p className="mt-1.5 text-xs text-stone-600 dark:text-slate-300">
                {currentBadge.descVi}
              </p>
            </div>

            {/* AI Tutor Avatar Orb */}
            <div className="my-7 flex flex-col items-center">
              <div
                className={cn(
                  "relative flex h-28 w-28 items-center justify-center rounded-full border-2 transition-all duration-300",
                  studioState === "speaking"
                    ? "scale-105 border-emerald-500 bg-emerald-50 dark:bg-emerald-500/20 shadow-[0_0_25px_rgba(16,185,129,0.25)]"
                    : studioState === "listening"
                      ? "scale-105 border-rose-500 bg-rose-50 dark:bg-rose-500/20 shadow-[0_0_25px_rgba(244,63,94,0.25)]"
                      : studioState === "processing"
                        ? "border-amber-500 bg-amber-50 dark:bg-amber-500/20 animate-pulse"
                        : "border-teal-600/40 bg-teal-50 dark:border-teal-400/60 dark:bg-teal-500/15"
                )}
              >
                <span className="text-4xl">
                  {activeLanguage === "zh" ? "🇨🇳" : "🇬🇧"}
                </span>
              </div>
              <div className="mt-3 text-base font-bold text-slate-900 dark:text-white text-center">
                {session?.scenario_title || "AI Native Voice Tutor"}
              </div>
              <div className="mt-0.5 flex flex-wrap items-center justify-center gap-2 text-xs font-semibold text-[#0F766E] dark:text-teal-300">
                <span>{session?.target_level} • Implicit Recasting Active</span>
                <GenerationMetaBadge meta={selectedScenario?.generation_meta} />
              </div>
            </div>

            {/* Real-Time AudioContext 28-Bar Voice Waveform */}
            <div
              className="flex h-20 items-center justify-center gap-1 px-4"
              aria-label="Real-time voice waveform"
            >
              {waveformBars.map((heightPct, idx) => (
                <div
                  key={idx}
                  className={cn(
                    "w-1.5 rounded-full transition-all duration-75",
                    studioState === "listening"
                      ? isSpeechDetected
                        ? "bg-rose-600 dark:bg-rose-400"
                        : "bg-rose-300 dark:bg-rose-500/50"
                      : studioState === "speaking"
                        ? "bg-emerald-500 dark:bg-emerald-400"
                        : studioState === "processing"
                          ? "bg-amber-500 dark:bg-amber-400"
                          : "bg-[#0F766E]/60 dark:bg-teal-400/40"
                  )}
                  style={{ height: `${heightPct}%` }}
                />
              ))}
            </div>

            {/* Live Mic RMS VAD & Interim Partial Transcript */}
            {(studioState === "listening" || livePartialTranscript) && (
              <div className="mt-3 rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F5] dark:bg-slate-950 p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-slate-700 dark:text-slate-300">
                    Mic RMS VAD: {(micRmsLevel * 100).toFixed(1)}%{" "}
                    <span
                      className={cn(
                        "ml-1 inline-block rounded-md px-1.5 py-0.5 text-[10px] font-bold",
                        isSpeechDetected
                          ? "bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300"
                          : "bg-stone-200 text-stone-700 dark:bg-slate-800 dark:text-slate-300"
                      )}
                    >
                      {isSpeechDetected ? "Speech Detected" : "Silence"}
                    </span>
                  </span>
                  <span className="text-[11px] font-mono text-stone-500 dark:text-slate-400">
                    {activeLanguage === "zh" ? "zh-CN" : "en-US"} • interim
                  </span>
                </div>
                <p
                  className={cn(
                    "min-h-[1.5rem] text-slate-900 dark:text-white",
                    activeLanguage === "zh"
                      ? "font-hanzi text-xl font-semibold"
                      : "text-sm font-medium"
                  )}
                >
                  {livePartialTranscript || "Đang lắng nghe giọng nói của bạn..."}
                </p>
              </div>
            )}

            {/* Primary Studio Action Buttons: Microphone, Barge-in, Finish & Report */}
            <div className="mt-6 flex flex-wrap items-center justify-center gap-3 border-t border-stone-200 dark:border-white/10 pt-6">
              <button
                type="button"
                disabled={studioState === "processing"}
                onClick={handleToggleMicrophone}
                className={cn(
                  "inline-flex items-center gap-2 rounded-md px-6 py-3 text-xs font-bold transition-all active:scale-95 shadow-none disabled:opacity-50",
                  studioState === "listening"
                    ? "bg-rose-600 text-white hover:bg-rose-500"
                    : "bg-[#0F766E] text-white hover:bg-teal-800"
                )}
              >
                {studioState === "listening" ? (
                  <>
                    <MicOff className="h-4 w-4" />
                    <span>Dừng thu âm Mic</span>
                  </>
                ) : (
                  <>
                    <Mic className="h-4 w-4" />
                    <span>Nhấn Mic để nói trực tiếp</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={() => handleBargeInInterrupt(false)}
                className="inline-flex items-center gap-1.5 rounded-md border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-900 dark:border-amber-400/40 dark:bg-amber-500/20 dark:text-amber-200 dark:hover:bg-amber-500/30 px-4 py-3 text-xs font-bold transition shadow-none"
                title="Ngắt giọng AI (SpeechSynthesis.cancel) ngay lập tức để nói lại"
              >
                <Zap className="h-4 w-4 text-amber-700 dark:text-amber-300" />
                <span>Barge-in (Ngắt lời AI)</span>
              </button>

              <button
                type="button"
                disabled={loadingReport}
                onClick={() => void handleFinishAndGenerateReport()}
                className="inline-flex items-center gap-1.5 rounded-md border border-emerald-300 bg-emerald-50 hover:bg-emerald-100 text-emerald-900 dark:border-emerald-400/40 dark:bg-emerald-500/20 dark:text-emerald-200 dark:hover:bg-emerald-500/30 px-4 py-3 text-xs font-bold transition shadow-none"
              >
                <Square className="h-3.5 w-3.5 fill-current text-emerald-700 dark:text-emerald-300" />
                <span>
                  {loadingReport
                    ? "Đang tổng hợp..."
                    : "Kết thúc & Xem Báo cáo"}
                </span>
              </button>
            </div>

            {/* Real Latency Telemetry HUD */}
            <div className="mt-5 rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F5] dark:bg-slate-950 p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold uppercase tracking-wider text-[11px] text-[#0F766E] dark:text-teal-400">
                  Real Latency Telemetry HUD ({turnLatencies.length} turns)
                </span>
                <span className="text-[11px] text-stone-500 dark:text-slate-400">
                  Web Speech (Online) + Gemini
                </span>
              </div>
              <div className="mt-2.5 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2">
                  <div className="text-[10px] text-stone-500 dark:text-slate-400">
                    Turn RTT
                  </div>
                  <div className="font-mono text-xs font-bold text-slate-900 dark:text-white">
                    {latestTurnMetric ? `${latestTurnMetric.turn_rtt_ms} ms` : "—"}
                  </div>
                  <div className="text-[10px] font-mono text-stone-500 dark:text-slate-400">
                    p50: {rttP50 ?? "—"} | p95: {rttP95 ?? "—"}
                  </div>
                </div>
                <div className="rounded-lg border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2">
                  <div className="text-[10px] text-stone-500 dark:text-slate-400">
                    LLM Latency
                  </div>
                  <div className="font-mono text-xs font-bold text-[#0F766E] dark:text-teal-400">
                    {latestTurnMetric?.llm_latency_ms != null
                      ? `${latestTurnMetric.llm_latency_ms} ms`
                      : "—"}
                  </div>
                  <div className="text-[10px] font-mono text-stone-500 dark:text-slate-400">
                    p50: {llmP50 ?? "—"} ms
                  </div>
                </div>
                <div className="rounded-lg border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2">
                  <div className="text-[10px] text-stone-500 dark:text-slate-400">
                    First-Audio
                  </div>
                  <div className="font-mono text-xs font-bold text-emerald-700 dark:text-emerald-400">
                    {latestTurnMetric?.first_audio_latency_ms != null
                      ? `${latestTurnMetric.first_audio_latency_ms} ms`
                      : "—"}
                  </div>
                  <div className="text-[10px] font-mono text-stone-500 dark:text-slate-400">
                    p50: {firstAudioP50 ?? "—"} | p95: {firstAudioP95 ?? "—"}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 1-Click Sample Utterances */}
          {session && session.sample_utterances.length > 0 && (
            <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-none">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-teal-400">
                  🎙️ Câu nói mẫu nhanh (Implicit Recasting & Grammar Check)
                </span>
              </div>
              <p className="mt-1 text-xs text-stone-500 dark:text-slate-400">
                Nhấn câu mẫu để thử hội thoại trực tiếp với AI, kiểm tra cơ chế sửa lỗi ngầm và phản hồi ngữ pháp/diễn đạt:
              </p>

              <div className="mt-3 space-y-2.5">
                {session.sample_utterances.map((sample, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => void submitSpokenUtterance(sample.spoken_text)}
                    className="w-full rounded-md border border-stone-200 dark:border-slate-800 bg-stone-50 hover:bg-stone-100 dark:bg-slate-950/60 dark:hover:bg-slate-900 p-3.5 text-left transition"
                  >
                    <div className="flex items-center justify-between text-xs font-bold text-[#0F766E] dark:text-teal-400">
                      <span>{sample.label_vi}</span>
                      <span className="inline-flex items-center gap-1 rounded-md bg-[#0F766E] px-2 py-0.5 text-[10px] text-white shadow-none">
                        <Play className="h-2.5 w-2.5 fill-white" /> Thử nói
                      </span>
                    </div>
                    <div className={`mt-1 font-bold text-slate-900 dark:text-white ${activeLanguage === "zh" ? "text-xl font-hanzi" : "text-base leading-snug"}`}>
                      &ldquo;{sample.spoken_text}&rdquo;
                    </div>
                    {sample.phonetic_hint && (
                      <div className="mt-1">
                        {activeLanguage === "en" ? (
                          <IpaBadge phonetic={sample.phonetic_hint} language="en" size="sm" />
                        ) : (
                          <div className="text-xs font-medium text-stone-500 dark:text-slate-400">
                            {sample.phonetic_hint}
                          </div>
                        )}
                      </div>
                    )}
                    <div className="mt-1 text-[11px] text-stone-500 dark:text-slate-500">
                      💡 {sample.simulated_audio_note}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* IELTS Part 2 / HSKK Cue Card with 60s Prep Timer */}
          {session?.cue_card && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-50 dark:bg-amber-950/30 p-5 shadow-none">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-md border border-amber-500/30 bg-amber-100 dark:bg-amber-950/60 px-2.5 py-1 text-xs font-bold text-amber-800 dark:text-amber-300">
                  📋 CUE CARD PROMPT
                </span>
                <button
                  type="button"
                  onClick={() => setPrepCountdown(session.cue_card?.prep_time_seconds ?? 60)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-amber-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-amber-500 shadow-none transition"
                >
                  <Clock className="h-3.5 w-3.5" />
                  <span>
                    {prepCountdown !== null && prepCountdown > 0
                      ? `Chuẩn bị: ${prepCountdown}s`
                      : `Chuẩn bị 1 phút (${session.cue_card.prep_time_seconds}s)`}
                  </span>
                </button>
              </div>
              <h3 className="mt-2.5 text-sm font-bold text-slate-900 dark:text-white">
                {session.cue_card.topic_title}
              </h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-stone-600 dark:text-slate-300">
                {session.cue_card.bullet_points.map((bp, i) => (
                  <li key={i}>{bp}</li>
                ))}
              </ul>
              <p className="mt-3 text-[11px] italic text-amber-800/80 dark:text-amber-300/80">
                {session.cue_card.exam_note_vi}
              </p>
            </div>
          )}
        </div>

        {/* Right 6 cols: Live Transcript + Real-time Path B Acoustic/Grammar Analyzer */}
        <div className="space-y-6 lg:col-span-6">
          {/* Live Transcript Panel */}
          <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 sm:p-6 shadow-none">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 dark:border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <Eye className="h-4 w-4 text-[#0F766E] dark:text-teal-400" />
                <h2 className="text-base font-bold text-slate-900 dark:text-white">
                  Live Transcript & Recasting
                </h2>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setShowTranscript((v) => !v)}
                  className={cn(
                    "rounded-md px-2.5 py-1 text-[11px] font-bold border transition",
                    showTranscript
                      ? "border-stone-300 bg-stone-100 dark:border-slate-700 dark:bg-slate-800 text-slate-900 dark:text-white"
                      : "border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950 text-stone-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200"
                  )}
                >
                  {showTranscript ? "Ẩn chữ" : "Hiện chữ"}
                </button>
                <button
                  type="button"
                  onClick={() => setShowPhonetic((v) => !v)}
                  className={cn(
                    "rounded-md px-2.5 py-1 text-[11px] font-bold border transition",
                    showPhonetic
                      ? "border-[#0F766E] bg-[#0F766E] text-white shadow-none"
                      : "border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950 text-stone-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200"
                  )}
                >
                  {activeLanguage === "zh" ? "Pinyin" : "IPA"}
                </button>
                <button
                  type="button"
                  onClick={() => setShowTranslationVi((v) => !v)}
                  className={cn(
                    "rounded-md px-2.5 py-1 text-[11px] font-bold border transition",
                    showTranslationVi
                      ? "border-[#0F766E] bg-teal-50 dark:bg-teal-950/60 text-[#0F766E] dark:text-teal-300"
                      : "border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950 text-stone-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200"
                  )}
                >
                  Dịch Việt
                </button>
              </div>
            </div>

            {showTranscript ? (
              <div className="mt-4 max-h-[380px] space-y-3 overflow-y-auto pr-1">
                {messages.map((msg) => {
                  const isUser = msg.role === "user";
                  const hasMistake = Boolean(msg.grammar_feedback?.has_mistake);
                  return (
                    <div
                      key={msg.id}
                      className={cn(
                        "rounded-xl border p-4 text-xs transition",
                        isUser
                          ? "ml-6 border-teal-600/30 bg-teal-50/60 dark:bg-teal-950/30"
                          : "mr-6 border-stone-200 dark:border-slate-800 bg-stone-50/70 dark:bg-slate-950/70"
                      )}
                    >
                      <div className="flex items-center justify-between">
                        <span
                          className={cn(
                            "font-extrabold uppercase tracking-wider text-[11px]",
                            isUser ? "text-[#0F766E] dark:text-teal-400" : "text-emerald-700 dark:text-emerald-400"
                          )}
                        >
                          {isUser ? "Bạn (Learner)" : "AI Tutor"}
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            speakNativeAudio(
                              msg.transcript_text,
                              activeLanguage,
                              speechSpeed
                            )
                          }
                          className="flex h-7 w-7 items-center justify-center rounded-md border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-[#0F766E] dark:text-teal-400 hover:bg-teal-50 dark:hover:bg-teal-950/30 transition"
                          title="Nghe lại"
                        >
                          <Volume2 className="h-3.5 w-3.5" />
                        </button>
                      </div>

                      <p
                        className={`mt-1.5 ${
                          activeLanguage === "zh"
                            ? "font-hanzi text-xl font-semibold leading-relaxed"
                            : "text-[1.125rem] font-semibold leading-[1.6]"
                        } text-[#0F172A] dark:text-white`}
                      >
                        {msg.transcript_text}
                      </p>

                      {showPhonetic && msg.phonetic_annotation && (
                        <div className="mt-1.5">
                          {activeLanguage === "en" ? (
                            <IpaBadge phonetic={msg.phonetic_annotation} language="en" />
                          ) : (
                            <p className="font-mono font-medium text-[#0F766E] dark:text-teal-400 text-xs">
                              {msg.phonetic_annotation}
                            </p>
                          )}
                        </div>
                      )}

                      {showTranslationVi && msg.translation_vi && (
                        <p className="mt-1 text-stone-600 dark:text-slate-400">
                          → {msg.translation_vi}
                        </p>
                      )}

                      {isUser && hasMistake && (
                        <div className="mt-2 rounded-lg border border-amber-500/30 bg-amber-50 dark:bg-amber-950/40 p-2.5 text-[11px] text-amber-800 dark:text-amber-200">
                          <strong>🔍 Chẩn đoán (Path B):</strong> Câu chuẩn tự nhiên:{" "}
                          <span className="font-bold text-teal-800 dark:text-emerald-300">
                            &ldquo;{msg.grammar_feedback.recast_or_corrected_text}&rdquo;
                          </span>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="my-10 text-center text-xs text-stone-500 dark:text-slate-500">
                Đang ẩn Live Transcript để luyện phản xạ nghe thuần âm thanh.
              </div>
            )}
          </div>

          {/* 4-Layer Turn Feedback Separation & Honesty */}
          {latestGramDiag && (
            <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 sm:p-6 shadow-none space-y-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200 dark:border-slate-800 pb-3">
                <div className="inline-flex items-center gap-1.5 rounded-md border border-teal-600/25 bg-teal-50 dark:bg-teal-950/60 px-2.5 py-1 text-xs font-bold text-[#0F766E] dark:text-teal-300">
                  <BookOpen className="h-4 w-4" />
                  <span>PHẢN HỒI 4 LỚP (TÁCH BẠCH STT • GEMINI • ÂM HỌC)</span>
                </div>
                {lastRecordedMistakeTag && (
                  <span className="rounded-md border border-rose-500/30 bg-rose-50 dark:bg-rose-950/60 px-2 py-0.5 text-[11px] font-bold text-rose-700 dark:text-rose-300">
                    Ghi nhận lỗi: #{lastRecordedMistakeTag}
                  </span>
                )}
              </div>

              {/* Layer 1: Speech Transcript (Browser STT) */}
              <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F5] dark:bg-slate-950 p-3.5 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold uppercase tracking-wider text-[11px] text-[#0F766E] dark:text-teal-400">
                    1. Speech Transcript (Browser STT)
                  </span>
                  <span className="font-mono text-[11px] text-stone-500 dark:text-slate-400">
                    {lastMeasuredAudioMs ? `${lastMeasuredAudioMs} ms` : "—"} •{" "}
                    {latestGramDiag.fluency_wpm} WPM
                  </span>
                </div>
                <p
                  className={cn(
                    "font-semibold text-slate-900 dark:text-white",
                    activeLanguage === "zh" ? "font-hanzi text-xl" : "text-sm"
                  )}
                >
                  &ldquo;{latestGramDiag.original_text}&rdquo;
                </p>
              </div>

              {/* Layer 2: Grammar Correction (Gemini) */}
              <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F5] dark:bg-slate-950 p-3.5 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold uppercase tracking-wider text-[11px] text-slate-800 dark:text-slate-200">
                    2. Grammar Correction (Gemini)
                  </span>
                  <span
                    className={cn(
                      "rounded-md border px-2 py-0.5 text-[10px] font-bold",
                      latestGramDiag.has_mistake
                        ? "border-amber-500/30 bg-amber-50 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                        : "border-emerald-500/30 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                    )}
                  >
                    {latestGramDiag.has_mistake ? "Cần chỉnh sửa" : "Đúng ngữ pháp"}
                  </span>
                </div>
                {latestGramDiag.recast_or_corrected_text && (
                  <p className="font-semibold text-[#0F766E] dark:text-teal-300">
                    Câu chuẩn gợi ý: &ldquo;{latestGramDiag.recast_or_corrected_text}&rdquo;
                  </p>
                )}
                <p className="text-stone-600 dark:text-slate-400 leading-relaxed">
                  {latestGramDiag.explanation_vi}
                </p>
              </div>

              {/* Layer 3: Semantic & Expression Feedback (Gemini) */}
              <div className="rounded-xl border border-emerald-600/25 bg-emerald-50/70 dark:bg-emerald-950/30 p-3.5 text-xs space-y-1.5">
                <div className="font-bold uppercase tracking-wider text-[11px] text-emerald-800 dark:text-emerald-300">
                  3. Semantic & Expression Feedback (Gemini)
                </div>
                <p className="font-semibold text-emerald-900 dark:text-emerald-200">
                  Diễn đạt tự nhiên nâng cấp: &ldquo;
                  {latestGramDiag.upgraded_native_expression}&rdquo;
                </p>
                {latestPronDiag?.summary_vi && (
                  <p className="text-emerald-800/80 dark:text-emerald-300/80 text-[11px]">
                    {latestPronDiag.summary_vi}
                  </p>
                )}
              </div>

              {/* Layer 4: Pronunciation Assessment (Honest UNSUPPORTED Badge) */}
              <div className="rounded-xl border border-amber-300 dark:border-amber-500/30 bg-amber-50/80 dark:bg-amber-950/30 p-3.5 text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold uppercase tracking-wider text-[11px] text-amber-900 dark:text-amber-200">
                    4. Pronunciation Assessment
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-100 dark:bg-amber-950 px-2 py-0.5 text-[10px] font-extrabold text-amber-900 dark:text-amber-200">
                    <AlertTriangle className="h-3 w-3" />
                    UNSUPPORTED (No Acoustic Phoneme Model)
                  </span>
                </div>
                <p className="text-amber-900/90 dark:text-amber-200/90 leading-relaxed">
                  Pipeline hiện tại chạy trực tuyến qua Browser SpeechRecognition → Gemini API → Browser SpeechSynthesis, không có mô hình DSP âm học nên không chấm điểm âm vị hay thanh điệu.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Post-Session Diagnostic Report Section */}
      {postReport && (
        <section className="rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 sm:p-8 shadow-none">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-stone-200 dark:border-slate-800 pb-4">
            <div>
              <div className="inline-flex items-center gap-2 rounded-md border border-teal-600/25 bg-teal-50 dark:bg-teal-950/60 px-3 py-1 text-xs font-bold text-[#0F766E] dark:text-teal-300">
                <FileBarChart2 className="h-4 w-4" />
                <span>POST-SESSION DIAGNOSTIC REPORT</span>
              </div>
              <h2 className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                Tổng kết: {postReport.scenario_title}
              </h2>
              <p className="mt-1 text-xs text-stone-500 dark:text-slate-400 max-w-2xl">
                {postReport.coach_summary_vi}
              </p>
            </div>

            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-[#0F766E] px-5 py-3 text-center text-white shadow-none">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-teal-100">
                  Overall Score
                </div>
                <div className="text-2xl font-extrabold">
                  {postReport.overall_score}/100
                </div>
              </div>
            </div>
          </div>

          {/* 4 Metric Cards */}
          <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-xl border border-amber-300 dark:border-amber-500/30 bg-amber-50/70 dark:bg-amber-950/30 p-4">
              <div className="text-xs font-medium text-amber-800 dark:text-amber-300">
                Pronunciation Assessment
              </div>
              <div className="mt-1 text-xs font-extrabold text-amber-900 dark:text-amber-200">
                UNSUPPORTED (No Acoustic Phoneme Model)
              </div>
            </div>
            <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950/80 p-4">
              <div className="text-xs font-medium text-stone-500 dark:text-slate-400">
                Độ chính xác Ngữ pháp
              </div>
              <div className="mt-1 text-xl font-extrabold text-emerald-700 dark:text-emerald-400">
                {postReport.grammar_accuracy_score}%
              </div>
            </div>
            <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950/80 p-4">
              <div className="text-xs font-medium text-stone-500 dark:text-slate-400">
                Tốc độ nói (Fluency)
              </div>
              <div className="mt-1 text-xl font-extrabold text-slate-900 dark:text-white">
                {postReport.fluency_wpm} WPM
              </div>
            </div>
            <div className="rounded-xl border border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950/80 p-4">
              <div className="text-xs font-medium text-stone-500 dark:text-slate-400">
                Độ ngập ngừng
              </div>
              <div className="mt-1 text-sm font-extrabold text-slate-700 dark:text-slate-200">
                {postReport.hesitation_rate_label}
              </div>
            </div>
          </div>

          {/* Official Rubric Breakdown (IELTS 4 Criteria or HSKK) */}
          <div className="mt-6 rounded-xl border border-stone-200 dark:border-slate-800 bg-stone-50/60 dark:bg-slate-950/60 p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-teal-400">
              Tiêu chí Chuẩn (Exam Rubric Breakdown):
            </h3>
            <div className="mt-2.5 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              {Object.entries(postReport.exam_rubric_breakdown).map(
                ([k, val]) => (
                  <div
                    key={k}
                    className="rounded-lg border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-3 text-xs"
                  >
                    <div className="font-medium text-stone-500 dark:text-slate-400">{k}</div>
                    <div className="mt-0.5 font-bold text-slate-900 dark:text-white">
                      {val}
                    </div>
                  </div>
                )
              )}
            </div>
          </div>

          {/* Grammar & Vocabulary Comparison List */}
          {postReport.grammar_and_vocab_corrections.length > 0 && (
            <div className="mt-6 space-y-3">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                So sánh Câu nói & Phiên bản Tự nhiên / Nâng cấp:
              </h3>
              {postReport.grammar_and_vocab_corrections.map((item, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-stone-200 dark:border-slate-800 bg-stone-50/70 dark:bg-slate-950/70 p-4 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-700 dark:text-slate-300">
                      Lượt nói #{i + 1}
                    </span>
                    {item.has_mistake ? (
                      <span className="inline-flex items-center gap-1 rounded-md border border-rose-500/30 bg-rose-50 dark:bg-rose-950/60 px-2 py-0.5 font-bold text-rose-700 dark:text-rose-300">
                        <AlertTriangle className="h-3.5 w-3.5" /> Lưu ý (#{item.category_tag})
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-50 dark:bg-emerald-950/60 px-2 py-0.5 font-bold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Chuẩn xác
                      </span>
                    )}
                  </div>
                  <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <div className="rounded-lg border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-2.5">
                      <span className="font-medium text-stone-500 dark:text-slate-400">Bạn nói: </span>
                      <span className="font-semibold text-slate-900 dark:text-white">
                        {item.original_text}
                      </span>
                    </div>
                    <div className="rounded-lg border border-emerald-600/25 bg-emerald-50 dark:bg-emerald-950/40 p-2.5 text-emerald-800 dark:text-emerald-200">
                      <span className="font-medium text-emerald-700 dark:text-emerald-400">Nâng cấp tự nhiên: </span>
                      <span className="font-semibold">
                        {item.upgraded_native_expression ||
                          item.recast_or_corrected_text}
                      </span>
                    </div>
                  </div>
                  <p className="mt-2 text-stone-600 dark:text-slate-400">💡 {item.explanation_vi}</p>
                </div>
              ))}
            </div>
          )}

          {/* Suggested Expressions & 1-Click Save to FSRS */}
          <div className="mt-6 border-t border-stone-200 dark:border-slate-800 pt-5">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Từ vựng & Cách diễn đạt đề xuất (Lưu vào FSRS):
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
              {postReport.suggested_vocabulary.map((card) => {
                const savedMsg = savedVocabTerms[card.term];
                return (
                  <div
                    key={card.term}
                    className="flex flex-col justify-between rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-950/70 p-4 shadow-none"
                  >
                    <div>
                      <div className="flex items-center justify-between">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-base font-bold font-hanzi text-slate-900 dark:text-white">
                            {card.term}
                          </span>
                          {activeLanguage === "en" ? (
                            <IpaBadge phonetic={card.phonetic} language="en" size="sm" />
                          ) : (
                            <span className="text-xs font-mono font-medium text-[#0F766E] dark:text-teal-400">
                              {card.phonetic}
                            </span>
                          )}
                          {card.sino_vietnamese && (
                            <span className="rounded border border-amber-500/30 bg-amber-50 dark:bg-amber-950/60 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:text-amber-300">
                              Hán-Việt: {card.sino_vietnamese}
                            </span>
                          )}
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            speakNativeAudio(
                              card.term,
                              postReport.language_code
                            )
                          }
                          className="flex h-8 w-8 items-center justify-center rounded-md border border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-900 text-[#0F766E] dark:text-teal-400 hover:bg-stone-100 transition"
                        >
                          <Volume2 className="h-4 w-4" />
                        </button>
                      </div>
                      <p className="mt-1 text-xs font-semibold text-slate-800 dark:text-slate-200">
                        {card.meaning_vi} ({card.meaning_en})
                      </p>
                      <p className="mt-1 text-xs italic text-stone-500 dark:text-slate-400">
                        &ldquo;{card.example_target}&rdquo; — {card.example_vi}
                      </p>
                    </div>

                    <div className="mt-3 pt-2">
                      {savedMsg ? (
                        <div className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700 dark:text-emerald-400">
                          <CheckCircle2 className="h-4 w-4" />
                          <span>{savedMsg}</span>
                        </div>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void handleSaveSuggestedVocab(card)}
                          className="inline-flex items-center gap-1.5 rounded-md bg-[#0F766E] hover:bg-teal-800 px-3.5 py-2 text-xs font-bold text-white shadow-none transition"
                        >
                          <BookmarkPlus className="h-3.5 w-3.5" />
                          <span>Lưu vào Hàng đợi FSRS</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Continuous Speaking Practice Action Box */}
          <div className="mt-8 flex flex-col sm:flex-row items-center justify-between gap-4 p-5 rounded-xl border border-teal-200 dark:border-teal-800 bg-[#F0FDF4] dark:bg-teal-950/40">
            <div>
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md bg-[#0F766E]/10 text-[#0F766E] dark:text-teal-300 text-xs font-bold uppercase tracking-wider">
                <BookOpen className="w-3.5 h-3.5" />
                <span>Luyện tập hội thoại liên tục</span>
              </div>
              <h4 className="text-base font-bold text-slate-900 dark:text-white mt-1">
                Hoàn thành buổi luyện nói! Sẵn sàng cho thử thách tiếp theo?
              </h4>
              <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5 max-w-xl leading-relaxed">
                Hệ thống tự động khởi tạo chủ đề luyện nói và câu hỏi mới phù hợp với trình độ CEFR của bạn, không lặp lại chủ đề vừa luyện.
              </p>
            </div>
            <button
              type="button"
              disabled={generatingNewSpeaking}
              onClick={handleGenerateNewSpeakingPractice}
              className="inline-flex items-center gap-2 rounded-md bg-[#0F766E] hover:bg-teal-800 px-5 py-3 text-xs font-bold text-white transition shadow-none disabled:opacity-50 shrink-0"
            >
              {generatingNewSpeaking ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Đang khởi tạo bài mới...</span>
                </>
              ) : (
                <>
                  <PlusCircle className="w-4 h-4" />
                  <span>New Speaking Practice / Luyện nói tiếp</span>
                </>
              )}
            </button>
          </div>

          {speakingGenError && (
            <div className="mt-4">
              <ErrorBanner
                title="Không thể tạo chủ đề luyện nói mới (AI)"
                message={speakingGenError}
                onRetry={() => void handleGenerateNewSpeakingPractice()}
              />
            </div>
          )}
        </section>
      )}
    </div>
  );
}
