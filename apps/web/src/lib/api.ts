import {
  AdaptiveAnalyticsHubResponse,
  DashboardOverview,
  DictionaryEntryItem,
  EvaluateHanziStrokeResponse,
  ExamCenterOverviewResponse,
  FSRSDeckOverviewResponse,
  GenerateRemediationResponse,
  GenerationMeta,
  LanguageCode,
  LessonDetail,
  ListeningTrackItem,
  MistakeLedgerItem,
  PlacementTestCatalogResponse,
  PostSessionDiagnosticReport,
  ProcessVoiceTurnResponse,
  ReadingPassageItem,
  RoadmapData,
  SubmitFSRSReviewResponse,
  SubmitLessonExerciseResponse,
  SubmitListeningExerciseResponse,
  SubmitMockTestResponse,
  SubmitPlacementTestResponse,
  SubmitReadingQuizResponse,
  SubmitRemediationResponse,
  SubmitWritingEvaluationResponse,
  SuggestedVocabCard,
  TranslateAndAnalyzeResponse,
  UserMe,
  VoiceModeType,
  VoiceScenarioPreset,
  VoiceSessionDetail,
  WritingCatalogResponse,
  WritingTaskPrompt,
} from "@/types";

export type { GenerationMeta };

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
export const WS_BASE_URL =
  process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/api/v1";

// In-memory access token only (never persisted to localStorage); cross-request sessions rely on HttpOnly cookies.
let inMemoryAccessToken: string | null = null;

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

function extractErrorMessage(errJson: unknown, status: number): string {
  if (errJson && typeof errJson === "object") {
    const record = errJson as Record<string, unknown>;
    const detail = record.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (detail && typeof detail === "object" && !Array.isArray(detail)) {
      const detailObj = detail as Record<string, unknown>;
      if (typeof detailObj.message === "string" && detailObj.message.trim()) {
        return detailObj.message;
      }
      if (typeof detailObj.error === "string" && detailObj.error.trim()) {
        return detailObj.error;
      }
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const msgs = detail
        .map((item) =>
          item &&
          typeof item === "object" &&
          typeof (item as Record<string, unknown>).msg === "string"
            ? ((item as Record<string, unknown>).msg as string)
            : null
        )
        .filter((msg): msg is string => Boolean(msg));
      if (msgs.length > 0) return msgs.join("; ");
    }
    if (typeof record.message === "string" && record.message.trim()) {
      return record.message;
    }
    if (detail !== undefined) {
      return JSON.stringify(detail);
    }
  }
  if (status === 429) {
    return "Hạn mức AI đã tạm hết (429). Vui lòng đợi một lát rồi thử lại.";
  }
  if (status === 503) {
    return "Dịch vụ AI tạo bài tạm thời không khả dụng (503). Vui lòng thử lại sau.";
  }
  return `HTTP ${status}`;
}

async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    credentials: "include",
    headers,
  });

  if (!res.ok) {
    let errorDetail = extractErrorMessage(null, res.status);
    try {
      const errJson = await res.json();
      errorDetail = extractErrorMessage(errJson, res.status);
    } catch {
      // ignore json parse error
    }
    const err = new Error(errorDetail) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }

  return res.json() as Promise<T>;
}

export const apiClient = {
  async demoLogin(): Promise<{
    user: UserMe;
    tokens: { access_token: string; refresh_token: string };
  }> {
    const data = await apiFetch<{
      user: UserMe;
      tokens: { access_token: string; refresh_token: string };
    }>("/auth/demo-login", {
      method: "POST",
    });
    setAccessToken(data.tokens.access_token);
    return data;
  },

  async login(
    email: string,
    password: string
  ): Promise<{
    user: UserMe;
    tokens: { access_token: string; refresh_token: string };
  }> {
    const data = await apiFetch<{
      user: UserMe;
      tokens: { access_token: string; refresh_token: string };
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setAccessToken(data.tokens.access_token);
    return data;
  },

  async register(payload: {
    email: string;
    password: string;
    full_name: string;
    active_language_code: LanguageCode;
  }): Promise<{
    user: UserMe;
    tokens: { access_token: string; refresh_token: string };
  }> {
    const data = await apiFetch<{
      user: UserMe;
      tokens: { access_token: string; refresh_token: string };
    }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setAccessToken(data.tokens.access_token);
    return data;
  },

  async refreshSession(): Promise<{
    access_token: string;
    refresh_token: string;
  }> {
    const data = await apiFetch<{
      access_token: string;
      refresh_token: string;
    }>("/auth/refresh", {
      method: "POST",
    });
    setAccessToken(data.access_token);
    return data;
  },

  async logout(): Promise<void> {
    try {
      await apiFetch<{ status: string }>("/auth/logout", {
        method: "POST",
      });
    } finally {
      setAccessToken(null);
    }
  },

  async getMe(): Promise<UserMe> {
    return apiFetch<UserMe>("/auth/me");
  },

  async updatePreferences(payload: {
    active_language_code?: LanguageCode;
    daily_goal_minutes?: number;
    learning_preferences?: Record<string, unknown>;
  }): Promise<UserMe> {
    return apiFetch<UserMe>("/users/me/preferences", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  async getDashboardOverview(lang?: LanguageCode): Promise<DashboardOverview> {
    const query = lang ? `?lang=${lang}` : "";
    return apiFetch<DashboardOverview>(`/dashboard/overview${query}`);
  },

  async getRoadmap(lang?: LanguageCode): Promise<RoadmapData> {
    const query = lang ? `?lang=${lang}` : "";
    return apiFetch<RoadmapData>(`/roadmap${query}`);
  },

  async getLessonDetail(lessonId: string): Promise<LessonDetail> {
    return apiFetch<LessonDetail>(`/lessons/${lessonId}`);
  },

  async submitLessonExercise(
    lessonId: string,
    exerciseId: string,
    answers: Array<{ question_id: string; user_answer: string }>
  ): Promise<SubmitLessonExerciseResponse> {
    return apiFetch<SubmitLessonExerciseResponse>(`/lessons/${lessonId}/submit`, {
      method: "POST",
      body: JSON.stringify({
        exercise_id: exerciseId,
        answers,
      }),
    });
  },

  async listMistakes(lang?: LanguageCode): Promise<MistakeLedgerItem[]> {
    const query = lang ? `?lang=${lang}` : "";
    return apiFetch<MistakeLedgerItem[]>(`/users/me/mistakes${query}`);
  },

  async listVoiceScenarios(lang?: LanguageCode): Promise<VoiceScenarioPreset[]> {
    const query = lang ? `?lang=${lang}` : "";
    return apiFetch<VoiceScenarioPreset[]>(`/voice/scenarios${query}`);
  },

  async startVoiceSession(payload: {
    language_code: LanguageCode;
    mode: VoiceModeType;
    scenario_id?: string;
    speech_speed?: number;
  }): Promise<VoiceSessionDetail> {
    return apiFetch<VoiceSessionDetail>("/voice/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async processVoiceTurn(
    conversationId: string,
    payload: {
      spoken_text: string;
      audio_duration_ms?: number;
      speech_speed?: number;
      barge_in_triggered?: boolean;
    }
  ): Promise<ProcessVoiceTurnResponse> {
    return apiFetch<ProcessVoiceTurnResponse>(
      `/voice/sessions/${conversationId}/turn`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  async completeVoiceSession(
    conversationId: string
  ): Promise<PostSessionDiagnosticReport> {
    return apiFetch<PostSessionDiagnosticReport>(
      `/voice/sessions/${conversationId}/complete`,
      {
        method: "POST",
      }
    );
  },

  async saveVoiceVocabToFSRS(
    language_code: LanguageCode,
    card: SuggestedVocabCard
  ): Promise<{
    user_vocabulary_id: string;
    vocabulary_id: string;
    term: string;
    status_message_vi: string;
  }> {
    return apiFetch("/voice/save-vocab-to-fsrs", {
      method: "POST",
      body: JSON.stringify({
        language_code,
        ...card,
      }),
    });
  },

  async generateSpeakingScenario(
    payloadOrLang:
      | string
      | {
          language_code: string;
          mode?: VoiceModeType;
          level?: string;
          topic?: string;
          exclude_ids?: string[];
        },
    mode?: VoiceModeType,
    exclude_ids?: string[]
  ): Promise<VoiceScenarioPreset> {
    const body =
      typeof payloadOrLang === "string"
        ? {
            language_code: payloadOrLang,
            mode,
            exclude_ids: exclude_ids || [],
          }
        : {
            ...payloadOrLang,
            exclude_ids: payloadOrLang.exclude_ids || [],
          };
    return apiFetch<VoiceScenarioPreset>("/voice/generate-scenario", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  // Phase 3: Listening, Reading, Writing & FSRS
  async getListeningTracks(lang: LanguageCode): Promise<ListeningTrackItem[]> {
    return apiFetch<ListeningTrackItem[]>(`/skills/listening/tracks?lang=${lang}`);
  },

  async generateListeningTrack(
    payloadOrLang:
      | string
      | {
          language_code: string;
          level?: string;
          topic?: string;
          exclude_ids?: string[];
        },
    exclude_ids?: string[]
  ): Promise<ListeningTrackItem> {
    const body =
      typeof payloadOrLang === "string"
        ? {
            language_code: payloadOrLang,
            exclude_ids: exclude_ids || [],
          }
        : {
            ...payloadOrLang,
            exclude_ids: payloadOrLang.exclude_ids || [],
          };
    return apiFetch<ListeningTrackItem>("/skills/listening/generate", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  async submitListeningExercise(payload: {
    track_id: string;
    dictation_answers: Record<string, string>;
    quiz_answers: Record<string, string>;
  }): Promise<SubmitListeningExerciseResponse> {
    return apiFetch<SubmitListeningExerciseResponse>("/skills/listening/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getReadingPassages(lang: LanguageCode): Promise<ReadingPassageItem[]> {
    return apiFetch<ReadingPassageItem[]>(`/skills/reading/passages?lang=${lang}`);
  },

  async generateReadingPassage(payload: {
    language_code: string;
    level?: string;
    topic?: string;
    exclude_ids?: string[];
  }): Promise<ReadingPassageItem> {
    return apiFetch<ReadingPassageItem>("/skills/reading/generate", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        exclude_ids: payload.exclude_ids || [],
      }),
    });
  },

  async submitReadingQuiz(payload: {
    passage_id: string;
    answers: Record<string, string>;
  }): Promise<SubmitReadingQuizResponse> {
    return apiFetch<SubmitReadingQuizResponse>("/skills/reading/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getWritingCatalog(lang: LanguageCode): Promise<WritingCatalogResponse> {
    return apiFetch<WritingCatalogResponse>(`/skills/writing/catalog?lang=${lang}`);
  },

  async generateWritingPrompt(payload: {
    language_code: string;
    level?: string;
    topic?: string;
    exclude_ids?: string[];
  }): Promise<WritingTaskPrompt> {
    return apiFetch<WritingTaskPrompt>("/skills/writing/generate", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        exclude_ids: payload.exclude_ids || [],
      }),
    });
  },

  async evaluateWritingSubmission(payload: {
    task_id: string;
    language_code: LanguageCode;
    user_essay: string;
  }): Promise<SubmitWritingEvaluationResponse> {
    return apiFetch<SubmitWritingEvaluationResponse>("/skills/writing/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async evaluateHanziStroke(payload: {
    character: string;
    strokes_drawn: number;
    mistake_count?: number;
    completed_order_correctly?: boolean;
  }): Promise<EvaluateHanziStrokeResponse> {
    return apiFetch<EvaluateHanziStrokeResponse>("/skills/writing/hanzi-stroke", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getFSRSDeck(lang: LanguageCode): Promise<FSRSDeckOverviewResponse> {
    return apiFetch<FSRSDeckOverviewResponse>(`/skills/fsrs/deck?lang=${lang}`);
  },

  async submitFSRSReview(payload: {
    user_vocabulary_id: string;
    rating: 1 | 2 | 3 | 4;
    review_duration_ms?: number;
  }): Promise<SubmitFSRSReviewResponse> {
    return apiFetch<SubmitFSRSReviewResponse>("/skills/fsrs/review", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // Phase 4: Adaptive Personalization, Placement Test & Mistake Remediation
  async getAdaptiveAnalyticsHub(
    lang: LanguageCode
  ): Promise<AdaptiveAnalyticsHubResponse> {
    return apiFetch<AdaptiveAnalyticsHubResponse>(`/adaptive/hub?lang=${lang}`);
  },

  async getPlacementTest(
    lang: LanguageCode
  ): Promise<PlacementTestCatalogResponse> {
    return apiFetch<PlacementTestCatalogResponse>(
      `/adaptive/placement-test?lang=${lang}`
    );
  },

  async submitPlacementTest(payload: {
    language_code: LanguageCode;
    answers: Record<string, string>;
  }): Promise<SubmitPlacementTestResponse> {
    return apiFetch<SubmitPlacementTestResponse>(
      "/adaptive/placement-test/submit",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  async generateRemediationSession(payload: {
    language_code: LanguageCode;
    mistake_ids?: string[];
  }): Promise<GenerateRemediationResponse> {
    return apiFetch<GenerateRemediationResponse>(
      "/adaptive/remediation/generate",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  async submitRemediationSession(payload: {
    language_code: LanguageCode;
    answers: Array<{ mistake_id: string; user_answer: string }>;
  }): Promise<SubmitRemediationResponse> {
    return apiFetch<SubmitRemediationResponse>("/adaptive/remediation/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // Phase 5: Exam Preparation Center (TOEIC, IELTS, HSK 3.0 & HSK 2.0)
  async getExamCenterOverview(
    lang: LanguageCode
  ): Promise<ExamCenterOverviewResponse> {
    return apiFetch<ExamCenterOverviewResponse>(`/exams/overview?lang=${lang}`);
  },

  async submitMockTest(payload: {
    mock_test_id: string;
    duration_seconds: number;
    answers: Record<string, string>;
  }): Promise<SubmitMockTestResponse> {
    return apiFetch<SubmitMockTestResponse>("/exams/submit", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  // Dictionary & Voice Sentence Translator
  async searchDictionary(
    query: string,
    lang: "all" | LanguageCode = "all",
    limit = 36
  ): Promise<DictionaryEntryItem[]> {
    const params = new URLSearchParams({
      q: query,
      lang,
      limit: String(limit),
    });
    return apiFetch<DictionaryEntryItem[]>(`/skills/dictionary/search?${params.toString()}`);
  },

  async translateAndAnalyze(payload: {
    text: string;
    source_lang?: string;
    target_lang?: string;
  }): Promise<TranslateAndAnalyzeResponse> {
    return apiFetch<TranslateAndAnalyzeResponse>("/skills/dictionary/translate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
