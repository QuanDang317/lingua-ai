"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Brain,
  Volume2,
  RotateCw,
  CheckCircle2,
  Clock,
  Layers,
  Flame,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { apiClient } from "@/lib/api";
import {
  FSRSCardItem,
  FSRSDeckOverviewResponse,
  SubmitFSRSReviewResponse,
} from "@/types";
import { speakNativeAudio } from "@/lib/utils";
import { IpaBadge } from "@/components/IpaBadge";
import { ErrorBanner } from "@/components/ErrorBanner";

export default function FSRSVocabularyPage() {
  const { activeLanguage, refreshUser } = useApp();
  const [deck, setDeck] = useState<FSRSDeckOverviewResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Active Flashcard Review State
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [isFlipped, setIsFlipped] = useState<boolean>(false);
  const [submittingRating, setSubmittingRating] = useState<boolean>(false);
  const [lastReviewFeedback, setLastReviewFeedback] =
    useState<SubmitFSRSReviewResponse | null>(null);

  const loadDeck = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getFSRSDeck(activeLanguage);
      setDeck(res);
      setCurrentIndex(0);
      setIsFlipped(false);
    } catch (err) {
      setError((err as Error).message || "Không thể tải danh sách thẻ từ vựng.");
    } finally {
      setLoading(false);
    }
  }, [activeLanguage]);

  useEffect(() => {
    setLastReviewFeedback(null);
    setActionError(null);
    void loadDeck();
  }, [loadDeck]);

  const speakText = (text: string) => {
    speakNativeAudio(text, activeLanguage);
  };

  const activeCard: FSRSCardItem | null =
    deck && deck.cards.length > 0
      ? deck.cards[currentIndex % deck.cards.length]
      : null;

  const handleRateCard = async (rating: 1 | 2 | 3 | 4) => {
    if (!activeCard) return;
    setSubmittingRating(true);
    setActionError(null);
    try {
      const res = await apiClient.submitFSRSReview({
        user_vocabulary_id: activeCard.user_vocabulary_id,
        rating,
        review_duration_ms: 2600,
      });
      setLastReviewFeedback(res);
      await loadDeck();
      await refreshUser();
    } catch (err) {
      setActionError((err as Error).message || "Không thể lưu kết quả ôn tập.");
    } finally {
      setSubmittingRating(false);
    }
  };

  if (loading) {
    return (
      <div className="p-8 space-y-6">
        <div className="h-28 rounded-xl bg-white dark:bg-slate-900/60 border border-stone-200 dark:border-slate-800 animate-pulse" />
        <div className="h-96 rounded-xl bg-white dark:bg-slate-900/60 border border-stone-200 dark:border-slate-800 animate-pulse" />
      </div>
    );
  }

  if (error || !deck) {
    return (
      <div className="p-6 lg:p-8 max-w-7xl mx-auto">
        <ErrorBanner
          title="Không thể tải Sổ từ vựng"
          message={error}
          onRetry={() => void loadDeck()}
        />
      </div>
    );
  }

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 p-6 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 shadow-sm">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-md bg-teal-50 dark:bg-teal-950/40 border border-teal-600/25 text-[#0F766E] dark:text-teal-400 text-xs font-semibold">
            <Brain className="w-3.5 h-3.5" />
            Ghi nhớ ngắt quãng thông minh
          </div>
          <h1 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">
            {activeLanguage === "zh"
              ? "Sổ từ vựng & Flashcard Tiếng Trung"
              : "Sổ từ vựng & Flashcard Tiếng Anh"}
          </h1>
          <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400 max-w-2xl">
            {activeLanguage === "zh"
              ? "Hệ thống tự động nhắc nhở ôn tập đúng thời điểm giúp bạn ghi nhớ chữ Hán, Pinyin và phát âm sâu vào trí nhớ dài hạn."
              : "Ôn tập từ vựng chuẩn Cambridge/Oxford theo chu kỳ ghi nhớ khoa học, tối ưu thời gian học mỗi ngày."}
          </p>
        </div>

        {/* Summary Metrics */}
        {deck && (
          <div className="grid grid-cols-3 gap-2.5 sm:gap-3 shrink-0">
            <div className="px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-center">
              <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">Cần ôn hôm nay</div>
              <div className="text-lg sm:text-xl font-extrabold text-amber-500">
                {deck.due_now_count}
              </div>
            </div>
            <div className="px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-center">
              <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">Tổng số thẻ</div>
              <div className="text-lg sm:text-xl font-extrabold text-slate-900 dark:text-white">
                {deck.total_cards}
              </div>
            </div>
            <div className="px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-center">
              <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">Độ nhớ TB</div>
              <div className="text-lg sm:text-xl font-extrabold text-emerald-500">
                {deck.average_retention_percent}%
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Scheduler Feedback Toast */}
      {lastReviewFeedback && (
        <div className="rounded-xl bg-emerald-950/40 border border-emerald-500/40 p-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 text-xs text-emerald-200">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>{lastReviewFeedback.scheduler_message_vi}</span>
          </div>
          <span className="px-2.5 py-1 rounded-md bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 text-xs font-bold shrink-0">
            +{lastReviewFeedback.xp_awarded} XP
          </span>
        </div>
      )}

      {actionError && (
        <ErrorBanner
          title="Lỗi cập nhật thẻ từ vựng"
          message={actionError}
        />
      )}

      {deck && activeCard && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left 7 Columns: Interactive FSRS Flashcard & 4 Rating Buttons */}
          <div className="lg:col-span-7 space-y-5">
            <div className="rounded-2xl bg-slate-900/95 border border-sky-500/30 p-6 space-y-6 shadow-xl">
              {/* Top Card Metadata */}
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-1 rounded-lg bg-sky-500/15 text-sky-300 border border-sky-500/30 font-semibold">
                    {activeCard.level_tag}
                  </span>
                  {activeCard.hsk2_level_tag && (
                    <span className="px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-300 border border-amber-500/30 font-semibold">
                      Quy chiếu: {activeCard.hsk2_level_tag}
                    </span>
                  )}
                  <span className="px-2.5 py-1 rounded-lg bg-slate-800 text-slate-300">
                    {activeCard.state_label}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-slate-400 font-mono">
                  <span>S: {activeCard.stability}d</span>
                  <span>D: {activeCard.difficulty}/10</span>
                  <span className="text-emerald-400">
                    R: {activeCard.retrievability_percent}%
                  </span>
                </div>
              </div>

              {/* Flashcard Body */}
              <div
                role="button"
                tabIndex={0}
                aria-pressed={isFlipped}
                aria-label={`Lật thẻ từ vựng ${activeCard.term}`}
                onClick={() => setIsFlipped((v) => !v)}
                onKeyDown={(e) => {
                  if (e.target !== e.currentTarget && (e.target as HTMLElement).closest("button")) {
                    return;
                  }
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setIsFlipped((v) => !v);
                  }
                }}
                className="cursor-pointer rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 hover:border-[#0F766E]/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0F766E] p-8 min-h-[260px] flex flex-col items-center justify-center text-center transition space-y-4 shadow-sm"
              >
                <div className="flex items-center gap-3">
                  <h2
                    className={`${
                      activeLanguage === "zh" ? "text-5xl font-chinese" : "text-4xl"
                    } font-bold text-slate-900 dark:text-white tracking-wide`}
                  >
                    {activeCard.term}
                  </h2>
                  <button
                    type="button"
                    aria-label={`Nghe phát âm ${activeCard.term}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      speakText(activeCard.term);
                    }}
                    className="p-2.5 rounded-md border border-stone-200 dark:border-slate-700 bg-stone-50 hover:bg-stone-100 dark:bg-slate-800 dark:hover:bg-slate-700 text-[#0F766E] dark:text-teal-400 transition"
                  >
                    <Volume2 className="w-5 h-5" />
                  </button>
                </div>

                {activeLanguage === "en" ? (
                  <IpaBadge phonetic={activeCard.phonetic} language="en" size="lg" />
                ) : (
                  <div className="text-base font-mono font-medium text-[#0F766E] dark:text-teal-400">
                    {activeCard.phonetic}
                  </div>
                )}

                {activeCard.sino_vietnamese && (
                  <div className="text-xs px-3 py-1 rounded-md bg-amber-50 dark:bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-300 dark:border-amber-500/30">
                    Âm Hán-Việt: <strong>{activeCard.sino_vietnamese}</strong>
                  </div>
                )}

                {!isFlipped ? (
                  <div className="pt-4 flex items-center gap-1.5 text-xs text-slate-400">
                    <RotateCw className="w-3.5 h-3.5" />
                    Nhấn vào thẻ để lật xem nghĩa tiếng Việt, ví dụ ngữ cảnh & thứ tự nét
                  </div>
                ) : (
                  <div className="w-full pt-4 border-t border-slate-800/80 space-y-3 text-left">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-bold text-emerald-300">
                        {activeCard.part_of_speech}: {activeCard.meaning_vi}
                      </span>
                      <span className="text-xs text-slate-400">
                        ({activeCard.meaning_en})
                      </span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-slate-950/90 border border-slate-800 space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-white">
                          Ví dụ: {activeCard.example_target}
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            speakText(activeCard.example_target);
                          }}
                          className="text-xs text-sky-400 hover:underline"
                        >
                          Nghe câu
                        </button>
                      </div>
                      {activeCard.example_phonetic && (
                        <div className="mt-1">
                          {activeLanguage === "en" ? (
                            <IpaBadge phonetic={activeCard.example_phonetic} language="en" size="sm" />
                          ) : (
                            <div className="text-[11px] font-mono text-stone-500 dark:text-slate-400">
                              {activeCard.example_phonetic}
                            </div>
                          )}
                        </div>
                      )}
                      <div className="text-xs text-slate-300">
                        → {activeCard.example_vi}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* 4 FSRS Rating Buttons (Again, Hard, Good, Easy) */}
              <div className="space-y-2">
                <div className="text-xs text-slate-400 text-center">
                  Đánh giá mức độ nhớ của bạn để thuật toán FSRS v4.5 lên lịch ôn tập tối ưu:
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <button
                    onClick={() => handleRateCard(1)}
                    disabled={submittingRating}
                    className="p-3 rounded-xl bg-rose-950/50 hover:bg-rose-900/60 border border-rose-500/40 text-center transition"
                  >
                    <div className="text-xs font-bold text-rose-300">
                      1. Again (Quên)
                    </div>
                    <div className="text-[11px] text-rose-200/80 mt-0.5">
                      {activeCard.interval_preview.again_label}
                    </div>
                  </button>
                  <button
                    onClick={() => handleRateCard(2)}
                    disabled={submittingRating}
                    className="p-3 rounded-xl bg-amber-950/50 hover:bg-amber-900/60 border border-amber-500/40 text-center transition"
                  >
                    <div className="text-xs font-bold text-amber-300">
                      2. Hard (Khó)
                    </div>
                    <div className="text-[11px] text-amber-200/80 mt-0.5">
                      {activeCard.interval_preview.hard_label}
                    </div>
                  </button>
                  <button
                    onClick={() => handleRateCard(3)}
                    disabled={submittingRating}
                    className="p-3 rounded-xl bg-emerald-950/50 hover:bg-emerald-900/60 border border-emerald-500/40 text-center transition"
                  >
                    <div className="text-xs font-bold text-emerald-300">
                      3. Good (Nhớ tốt)
                    </div>
                    <div className="text-[11px] text-emerald-200/80 mt-0.5">
                      {activeCard.interval_preview.good_label}
                    </div>
                  </button>
                  <button
                    onClick={() => handleRateCard(4)}
                    disabled={submittingRating}
                    className="p-3 rounded-xl bg-sky-950/50 hover:bg-sky-900/60 border border-sky-500/40 text-center transition"
                  >
                    <div className="text-xs font-bold text-sky-300">
                      4. Easy (Rất dễ)
                    </div>
                    <div className="text-[11px] text-sky-200/80 mt-0.5">
                      {activeCard.interval_preview.easy_label}
                    </div>
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Right 5 Columns: Full FSRS Deck Queue & Memory Stability Inspector */}
          <div className="lg:col-span-5 space-y-4">
            <div className="rounded-2xl bg-slate-900/90 border border-slate-800 p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <Layers className="w-4 h-4 text-sky-400" />
                  Danh sách Thẻ Từ Vựng FSRS ({deck.cards.length} thẻ)
                </h3>
                <span className="text-xs text-slate-400">
                  Click thẻ bất kỳ để ôn ngay
                </span>
              </div>

              <div className="space-y-2.5 max-h-[460px] overflow-y-auto pr-1">
                {deck.cards.map((card, idx) => {
                  const isCurrent =
                    card.user_vocabulary_id === activeCard.user_vocabulary_id;
                  return (
                    <button
                      key={card.user_vocabulary_id}
                      onClick={() => {
                        setCurrentIndex(idx);
                        setIsFlipped(false);
                      }}
                      className={`w-full text-left p-3.5 rounded-xl border transition flex items-center justify-between gap-3 ${
                        isCurrent
                          ? "bg-sky-950/50 border-sky-500/50"
                          : "bg-slate-950/70 border-slate-800 hover:border-slate-700"
                      }`}
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-bold text-white">
                            {card.term}
                          </span>
                          {activeLanguage === "en" ? (
                            <IpaBadge phonetic={card.phonetic} language="en" size="sm" />
                          ) : (
                            <span className="text-xs font-mono text-[#0F766E] dark:text-teal-400">
                              {card.phonetic}
                            </span>
                          )}
                          {card.sino_vietnamese && (
                            <span className="text-[11px] text-amber-300">
                              [{card.sino_vietnamese}]
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-300">
                          {card.meaning_vi}
                        </div>
                      </div>

                      <div className="text-right shrink-0 space-y-1">
                        <div
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold ${
                            card.is_due_now
                              ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                              : "bg-emerald-500/15 text-emerald-300"
                          }`}
                        >
                          {card.is_due_now ? (
                            <>
                              <Flame className="w-3 h-3" /> Đến hạn ôn
                            </>
                          ) : (
                            <>
                              <Clock className="w-3 h-3" /> S={card.stability}d
                            </>
                          )}
                        </div>
                        <div className="text-[10px] font-mono text-slate-400">
                          R: {card.retrievability_percent}% • D: {card.difficulty}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
