"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  PenTool,
  CheckCircle2,
  RotateCcw,
  FileText,
  Shuffle,
  Brush,
  Award,
  ArrowRight,
  Loader2,
  PlusCircle,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { apiClient } from "@/lib/api";
import {
  EvaluateHanziStrokeResponse,
  HanziCharacterStrokeSpec,
  SentenceReorderItem,
  SubmitWritingEvaluationResponse,
  WritingCatalogResponse,
  WritingTaskPrompt,
} from "@/types";
import { ErrorBanner } from "@/components/ErrorBanner";
import { GenerationMetaBadge } from "@/components/GenerationMetaBadge";

export default function AIWritingAndHanziPage() {
  const { activeLanguage, refreshUser } = useApp();
  const [catalog, setCatalog] = useState<WritingCatalogResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Essay Grader State
  const [selectedTask, setSelectedTask] = useState<WritingTaskPrompt | null>(
    null
  );
  const [essayText, setEssayText] = useState<string>("");
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [evaluationResult, setEvaluationResult] =
    useState<SubmitWritingEvaluationResponse | null>(null);
  const [generatingPrompt, setGeneratingPrompt] = useState<boolean>(false);
  const [generateError, setGenerateError] = useState<string | null>(null);

  // Sentence Reordering (连词成句) State
  const [selectedReorder, setSelectedReorder] =
    useState<SentenceReorderItem | null>(null);
  const [chosenSegments, setChosenSegments] = useState<string[]>([]);
  const [reorderChecked, setReorderChecked] = useState<boolean>(false);

  // Hanzi Stroke Order Interactive HTML5 Canvas State
  const [selectedHanzi, setSelectedHanzi] =
    useState<HanziCharacterStrokeSpec | null>(null);
  const [strokesDrawn, setStrokesDrawn] = useState<number>(0);
  const [isDrawing, setIsDrawing] = useState<boolean>(false);
  const [strokeEvalResult, setStrokeEvalResult] =
    useState<EvaluateHanziStrokeResponse | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const selectWritingTask = useCallback(
    (task: WritingTaskPrompt, prefillDraft = false) => {
      setSelectedTask(task);
      setEssayText(prefillDraft ? task.sample_student_draft || "" : "");
      setEvaluationResult(null);
      setActionError(null);
      setGenerateError(null);
    },
    []
  );

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    setActionError(null);
    setGenerateError(null);
    setEvaluationResult(null);
    setStrokeEvalResult(null);
    try {
      const res = await apiClient.getWritingCatalog(activeLanguage);
      setCatalog(res);
      if (res.tasks.length > 0) {
        selectWritingTask(res.tasks[0], true);
      } else {
        setSelectedTask(null);
      }
      if (res.sentence_reorders.length > 0) {
        setSelectedReorder(res.sentence_reorders[0]);
        setChosenSegments([]);
        setReorderChecked(false);
      }
      if (res.hanzi_characters.length > 0) {
        setSelectedHanzi(res.hanzi_characters[0]);
        setStrokesDrawn(0);
      } else {
        setSelectedHanzi(null);
      }
    } catch (err) {
      setError((err as Error).message || "Không thể tải danh sách bài luyện viết.");
    } finally {
      setLoading(false);
    }
  }, [activeLanguage, selectWritingTask]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  // Draw Tianzige (田字格) Calligraphy Grid on Canvas
  const resetCanvasGrid = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    // Outer border
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 2;
    ctx.strokeRect(2, 2, w - 4, h - 4);

    // Dashed guide lines (Tianzige)
    ctx.save();
    ctx.setLineDash([5, 5]);
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(w / 2, 0);
    ctx.lineTo(w / 2, h);
    ctx.moveTo(0, h / 2);
    ctx.lineTo(w, h / 2);
    ctx.moveTo(0, 0);
    ctx.lineTo(w, h);
    ctx.moveTo(w, 0);
    ctx.lineTo(0, h);
    ctx.stroke();
    ctx.restore();

    // Watermark target Hanzi character
    if (selectedHanzi) {
      ctx.save();
      ctx.font = "150px serif";
      ctx.fillStyle = "rgba(148, 163, 184, 0.13)";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(selectedHanzi.character, w / 2, h / 2 + 8);
      ctx.restore();
    }
  };

  useEffect(() => {
    resetCanvasGrid();
    setStrokesDrawn(0);
    setStrokeEvalResult(null);
  }, [selectedHanzi]);

  const startStroke = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const rect = canvas.getBoundingClientRect();
    setIsDrawing(true);
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 8;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(e.clientX - rect.left, e.clientY - rect.top);
  };

  const moveStroke = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const rect = canvas.getBoundingClientRect();
    ctx.lineTo(e.clientX - rect.left, e.clientY - rect.top);
    ctx.stroke();
  };

  const endStroke = () => {
    if (!isDrawing) return;
    setIsDrawing(false);
    setStrokesDrawn((prev) => prev + 1);
  };

  const handleGenerateNewPrompt = async () => {
    setGeneratingPrompt(true);
    setGenerateError(null);
    setActionError(null);
    try {
      const existingIds = (catalog?.tasks ?? []).map((t) => t.task_id);
      const newTask = await apiClient.generateWritingPrompt({
        language_code: activeLanguage,
        exclude_ids: existingIds,
      });
      setCatalog((prev) =>
        prev
          ? {
              ...prev,
              tasks: [
                newTask,
                ...prev.tasks.filter((t) => t.task_id !== newTask.task_id),
              ],
            }
          : prev
      );
      selectWritingTask(newTask, false);
    } catch (err) {
      setGenerateError(
        err instanceof Error && err.message
          ? err.message
          : "Không thể tạo đề viết mới lúc này. Vui lòng thử lại."
      );
    } finally {
      setGeneratingPrompt(false);
    }
  };

  const handleEvaluateWriting = async () => {
    if (!selectedTask || !essayText.trim()) return;
    setEvaluating(true);
    setActionError(null);
    try {
      const res = await apiClient.evaluateWritingSubmission({
        task_id: selectedTask.task_id,
        language_code: activeLanguage,
        user_essay: essayText,
      });
      setEvaluationResult(res);
      await refreshUser();
    } catch (err) {
      setActionError((err as Error).message || "Không thể chấm bài viết.");
    } finally {
      setEvaluating(false);
    }
  };

  const handleEvaluateHanzi = async () => {
    if (!selectedHanzi) return;
    setActionError(null);
    if (strokesDrawn <= 0) {
      setActionError("Vui lòng vẽ ít nhất 1 nét lên khung trước khi ghi nhận số nét.");
      return;
    }
    try {
      const res = await apiClient.evaluateHanziStroke({
        character: selectedHanzi.character,
        strokes_drawn: strokesDrawn,
        mistake_count: Math.abs(strokesDrawn - selectedHanzi.stroke_count),
        completed_order_correctly: false,
      });
      setStrokeEvalResult(res);
      await refreshUser();
    } catch (err) {
      setActionError((err as Error).message || "Không thể ghi nhận số nét chữ Hán.");
    }
  };

  if (loading) {
    return (
      <div className="p-8 space-y-6">
        <div className="h-24 rounded-xl bg-white dark:bg-slate-900/60 border border-stone-200 dark:border-slate-800 animate-pulse" />
        <div className="h-96 rounded-xl bg-white dark:bg-slate-900/60 border border-stone-200 dark:border-slate-800 animate-pulse" />
      </div>
    );
  }

  if (error || !catalog) {
    return (
      <div className="p-6 lg:p-8 max-w-7xl mx-auto">
        <ErrorBanner
          title="Không thể tải Luyện viết"
          message={error}
          onRetry={() => void loadCatalog()}
        />
      </div>
    );
  }

  const joinedReorder =
    activeLanguage === "zh"
      ? chosenSegments.join("")
      : chosenSegments.join(" ");
  const isReorderCorrect =
    selectedReorder && joinedReorder === selectedReorder.correct_sentence;

  return (
    <div className="p-6 lg:p-8 max-w-7xl mx-auto space-y-6">
      {actionError && (
        <ErrorBanner
          title="Không thể chấm bài viết"
          message={actionError}
          onRetry={
            essayText.trim() && selectedTask
              ? () => void handleEvaluateWriting()
              : undefined
          }
        />
      )}
      {generateError && (
        <ErrorBanner
          title="Không thể tạo đề viết mới (AI)"
          message={generateError}
          onRetry={() => void handleGenerateNewPrompt()}
        />
      )}
      {/* Header */}
      <div className="rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 p-5 sm:p-6 space-y-4 shadow-none">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-md bg-teal-50 dark:bg-teal-950/40 border border-teal-600/25 text-[#0F766E] dark:text-teal-400 text-xs font-semibold">
              <PenTool className="w-3.5 h-3.5" />
              Luyện kỹ năng viết & Chữ Hán
            </div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white">
              {activeLanguage === "zh"
                ? "Luyện viết câu, đoạn văn & Viết chữ Hán"
                : "Luyện viết đoạn văn & Luận tiếng Anh"}
            </h1>
            <p className="text-xs sm:text-sm text-stone-600 dark:text-slate-400 max-w-2xl">
              {activeLanguage === "zh"
                ? "Thực hành sắp xếp câu, viết đoạn văn và tập vẽ chữ Hán trong khung điền tự cách (đếm số nét — không chấm thứ tự nét tự động)."
                : "Thực hành viết các bài luận theo chủ đề, nhận nhận xét chi tiết về từ vựng, ngữ pháp và gợi ý nâng cấp bài viết."}
            </p>
          </div>

          <button
            type="button"
            disabled={generatingPrompt}
            onClick={() => void handleGenerateNewPrompt()}
            className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-md text-xs font-bold bg-[#0F766E] hover:bg-teal-800 text-white transition disabled:opacity-50 shrink-0"
          >
            {generatingPrompt ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <PlusCircle className="w-3.5 h-3.5" />
            )}
            <span>
              {generatingPrompt ? "Đang tạo đề viết..." : "Tạo đề viết mới (AI)"}
            </span>
          </button>
        </div>

        {/* Prompt Switcher Row */}
        {catalog.tasks.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-stone-200/80 dark:border-slate-800">
            <span className="text-[11px] font-semibold text-stone-500 dark:text-slate-400 mr-1">
              Đề viết ({catalog.tasks.length}):
            </span>
            {catalog.tasks.map((task) => {
              const isActive = selectedTask?.task_id === task.task_id;
              return (
                <button
                  key={task.task_id}
                  type="button"
                  onClick={() => selectWritingTask(task, false)}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium border transition ${
                    isActive
                      ? "bg-[#0F766E] text-white border-[#0F766E] font-semibold"
                      : "bg-[#FAF9F5] dark:bg-slate-950 text-[#0F172A] dark:text-slate-300 border-stone-200 dark:border-slate-700 hover:border-[#0F766E]"
                  }`}
                >
                  <span className="text-[10px] font-bold uppercase opacity-80">
                    {task.level_code}
                  </span>
                  <span className="truncate max-w-[200px]">{task.title}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left 7 Columns: AI Essay & Paragraph Writing Grader */}
        <div className="lg:col-span-7 space-y-6">
          {selectedTask && (
            <div className="rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 p-5 sm:p-6 space-y-4 shadow-none">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-[#0F766E] dark:text-teal-400 uppercase tracking-wider">
                      {selectedTask.task_type} • {selectedTask.level_code}
                    </span>
                    <GenerationMetaBadge meta={selectedTask.generation_meta} />
                  </div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white mt-0.5">
                    {selectedTask.title}
                  </h2>
                </div>
                {selectedTask.sample_student_draft && (
                  <button
                    type="button"
                    onClick={() => setEssayText(selectedTask.sample_student_draft)}
                    className="text-xs px-3 py-1.5 rounded-md bg-stone-50 hover:bg-stone-100 dark:bg-slate-800 dark:hover:bg-slate-700 border border-stone-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 font-medium transition"
                  >
                    Nạp bài nháp mẫu để test AI Grader
                  </button>
                )}
              </div>

              <div className="p-4 rounded-lg bg-stone-50 dark:bg-slate-950 border border-stone-200 dark:border-slate-800 space-y-2">
                <div className="text-xs font-bold text-[#0F766E] dark:text-teal-400">
                  Đề bài (Prompt):
                </div>
                <p className="text-sm text-slate-900 dark:text-white font-medium leading-relaxed">
                  {selectedTask.prompt_text}
                </p>
                <p className="text-xs text-stone-500 dark:text-slate-400">
                  {selectedTask.instructions_vi}
                </p>
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs text-stone-500 dark:text-slate-400">
                  <span className="font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 text-[#0F766E] dark:text-teal-400" />
                    Bài viết của bạn:
                  </span>
                  <span>
                    Độ dài tối thiểu khuyến nghị: {selectedTask.min_words_or_chars}{" "}
                    {activeLanguage === "zh" ? "chữ Hán" : "từ"}
                  </span>
                </div>
                <textarea
                  rows={6}
                  value={essayText}
                  onChange={(e) => setEssayText(e.target.value)}
                  className="w-full rounded-lg bg-stone-50/50 dark:bg-slate-950 border border-stone-200 dark:border-slate-700 focus:border-[#0F766E] focus:outline-none focus:ring-1 focus:ring-[#0F766E] p-4 text-sm text-slate-900 dark:text-white leading-relaxed placeholder-stone-400"
                  placeholder="Nhập bài viết của bạn tại đây..."
                />
              </div>

              <button
                onClick={handleEvaluateWriting}
                disabled={evaluating}
                className="w-full py-2.5 px-4 rounded-lg bg-[#0F766E] hover:bg-teal-800 disabled:opacity-50 text-white font-bold text-sm flex items-center justify-center gap-2 transition shadow-none"
              >
                <PenTool className="w-4 h-4 shrink-0" />
                <span>
                  {evaluating
                    ? "AI Writing Grader đang chấm điểm theo Rubric..."
                    : "Chấm điểm AI theo Rubric & Sinh Bản Viết Lại Nâng Cấp"}
                </span>
              </button>
            </div>
          )}

          {/* Evaluation Result Report */}
          {evaluationResult && (
            <div className="rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 p-5 sm:p-6 space-y-5 shadow-none">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-stone-200 dark:border-slate-800 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold text-[#0F766E] dark:text-teal-400 uppercase tracking-wider">
                      AI Writing Diagnostic Report
                    </span>
                    <GenerationMetaBadge meta={evaluationResult.generation_meta} />
                  </div>
                  <h3 className="text-xl font-bold text-slate-900 dark:text-white mt-0.5">
                    {evaluationResult.estimated_band_or_level} —{" "}
                    {evaluationResult.overall_score_100}/100 (+
                    {evaluationResult.xp_awarded} XP)
                  </h3>
                </div>
                <span className="px-3 py-1 rounded-md bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30 text-xs font-bold">
                  Độ dài: {evaluationResult.word_or_char_count}{" "}
                  {activeLanguage === "zh" ? "chữ Hán" : "từ"}
                </span>
              </div>

              <p className="text-xs text-slate-800 dark:text-slate-200 leading-relaxed bg-stone-50 dark:bg-slate-950 p-3.5 rounded-lg border border-stone-200 dark:border-slate-800">
                {evaluationResult.coach_feedback_vi}
              </p>

              {/* 4-Criteria Rubric Breakdown */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {Object.entries(evaluationResult.rubric_scores).map(
                  ([crit, desc]) => (
                    <div
                      key={crit}
                      className="p-3.5 rounded-lg bg-stone-50 dark:bg-slate-950 border border-stone-200 dark:border-slate-800 space-y-1"
                    >
                      <div className="text-xs font-bold text-[#0F766E] dark:text-teal-400 flex items-center gap-1.5">
                        <Award className="w-3.5 h-3.5" />
                        {crit}
                      </div>
                      <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">
                        {desc}
                      </p>
                    </div>
                  )
                )}
              </div>

              {/* Inline Grammar & Lexical Corrections */}
              <div className="space-y-2.5">
                <div className="text-xs font-bold uppercase tracking-wider text-amber-400">
                  Chi tiết sửa lỗi Ngữ pháp & Nâng cấp Từ vựng:
                </div>
                {evaluationResult.corrections.map((c, idx) => (
                  <div
                    key={idx}
                    className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 space-y-1.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="line-through text-rose-400 font-medium">
                        {c.original_snippet}
                      </span>
                      <ArrowRight className="w-3.5 h-3.5 text-slate-500" />
                      <span className="text-emerald-300 font-bold">
                        {c.corrected_snippet}
                      </span>
                      <span className="ml-auto px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px] font-mono">
                        {c.category_tag}
                      </span>
                    </div>
                    <p className="text-slate-300 leading-relaxed">
                      {c.explanation_vi}
                    </p>
                  </div>
                ))}
              </div>

              {/* Upgraded Band 8.0+ / HSK Advanced Rewrite */}
              <div className="p-4 rounded-xl bg-emerald-950/25 border border-emerald-500/30 space-y-2">
                <div className="text-xs font-bold text-emerald-300 uppercase">
                  Bản viết lại nâng cấp chuẩn Bản xứ (Upgraded Model Version):
                </div>
                <p className="text-sm text-white font-medium leading-relaxed">
                  {evaluationResult.upgraded_model_version}
                </p>
                <p className="text-xs text-slate-300 italic pt-1 border-t border-emerald-500/20">
                  Dịch nghĩa: {evaluationResult.upgraded_translation_vi}
                </p>
              </div>

              {/* Post-Evaluation AI Prompt Generation Box */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl border border-teal-200 dark:border-teal-800 bg-[#F0FDF4] dark:bg-teal-950/40">
                <div>
                  <h4 className="text-xs font-bold text-[#0F766E] dark:text-teal-300">
                    Đã chấm bài xong! Luyện thêm một đề viết mới?
                  </h4>
                  <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5">
                    Sinh đề bài viết mới phù hợp trình độ và không trùng với các đề đã luyện.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={generatingPrompt}
                  onClick={() => void handleGenerateNewPrompt()}
                  className="inline-flex items-center justify-center gap-1.5 rounded-md bg-[#0F766E] hover:bg-teal-800 px-4 py-2 text-xs font-bold text-white transition disabled:opacity-50 shrink-0"
                >
                  {generatingPrompt ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Đang tạo đề viết...</span>
                    </>
                  ) : (
                    <>
                      <PlusCircle className="w-3.5 h-3.5" />
                      <span>Tạo đề viết mới (AI)</span>
                    </>
                  )}
                </button>
              </div>

              {generateError && (
                <ErrorBanner
                  title="Không thể tạo đề viết mới (AI)"
                  message={generateError}
                  onRetry={() => void handleGenerateNewPrompt()}
                />
              )}
            </div>
          )}
        </div>

        {/* Right 5 Columns: Sentence Reordering (连词成句) & Interactive Hanzi Stroke Order Canvas */}
        <div className="lg:col-span-5 space-y-6">
          {/* Sentence Reordering */}
          {selectedReorder && (
            <div className="rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 p-5 space-y-4 shadow-none">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-[#0F172A] dark:text-white flex items-center gap-2">
                  <Shuffle className="w-4 h-4 text-[#0F766E] dark:text-teal-400 shrink-0" />
                  <span>Sắp xếp từ thành câu chuẩn ({selectedReorder.level_code})</span>
                </h3>
                <button
                  onClick={() => {
                    setChosenSegments([]);
                    setReorderChecked(false);
                  }}
                  className="text-xs px-2.5 py-1 rounded-md border border-stone-200 dark:border-slate-700 bg-stone-50 hover:bg-stone-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 inline-flex items-center gap-1 font-medium shrink-0"
                >
                  <RotateCcw className="w-3.5 h-3.5 shrink-0" />
                  <span>Làm lại</span>
                </button>
              </div>

              <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
                Nghĩa câu mục tiêu:{" "}
                <strong className="text-[#0F172A] dark:text-white font-semibold">
                  {selectedReorder.translation_vi}
                </strong>
              </p>

              {/* Available Segments */}
              <div className="flex flex-wrap gap-2">
                {selectedReorder.scrambled_segments.map((seg) => {
                  const used = chosenSegments.includes(seg);
                  return (
                    <button
                      key={seg}
                      disabled={used}
                      onClick={() =>
                        setChosenSegments((prev) => [...prev, seg])
                      }
                      className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                        used
                          ? "bg-slate-100 dark:bg-slate-950 text-slate-400 dark:text-slate-600 border-slate-200 dark:border-slate-800 opacity-50"
                          : "bg-white hover:bg-sky-50 dark:bg-slate-800 dark:hover:bg-sky-600/30 text-slate-800 dark:text-white border-slate-300 dark:border-slate-700 shadow-sm"
                      }`}
                    >
                      {seg}
                    </button>
                  );
                })}
              </div>

              {/* Assembled Output */}
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 min-h-[52px] flex items-center justify-between gap-2.5">
                <span className="text-sm font-bold text-sky-600 dark:text-sky-300 min-w-0 flex-1 break-words leading-relaxed">
                  {joinedReorder || "Click các cụm từ phía trên theo đúng thứ tự..."}
                </span>
                <button
                  onClick={() =>
                    setChosenSegments(
                      activeLanguage === "zh"
                        ? ["我已经", "把", "那份重要的报告", "发给经理了"]
                        : [
                            "Not only",
                            "does daily vocal practice",
                            "improve pronunciation,",
                            "but it also builds confidence",
                          ]
                    )
                  }
                  className="text-xs px-2.5 py-1 rounded bg-slate-200 hover:bg-slate-300 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-semibold shrink-0 transition"
                >
                  Xếp mẫu
                </button>
              </div>

              <button
                onClick={() => setReorderChecked(true)}
                className="w-full py-2.5 px-4 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold transition shadow-none"
              >
                Kiểm tra cấu trúc câu
              </button>

              {reorderChecked && (
                <div
                  className={`p-3.5 rounded-lg border text-xs space-y-1 ${
                    isReorderCorrect
                      ? "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-300 dark:border-emerald-500/30 text-emerald-900 dark:text-emerald-200"
                      : "bg-amber-50 dark:bg-amber-950/30 border-amber-300 dark:border-amber-500/30 text-amber-900 dark:text-amber-200"
                  }`}
                >
                  <div className="font-bold">
                    {isReorderCorrect
                      ? "Chính xác tuyệt đối!"
                      : `Đáp án chuẩn: ${selectedReorder.correct_sentence}`}
                  </div>
                  <div className="text-slate-700 dark:text-slate-300 leading-relaxed">
                    {selectedReorder.grammar_rule_vi}
                  </div>
                </div>
              )}
            </div>
          )}

              {/* Hanzi Practice Canvas (Chinese Mode - stroke count only) */}
          {catalog && catalog.hanzi_characters.length > 0 && selectedHanzi && (
            <div className="rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 p-5 space-y-4 shadow-none">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-[#0F172A] dark:text-white flex items-center gap-2">
                  <Brush className="w-4 h-4 text-[#0F766E] dark:text-amber-400 shrink-0" />
                  <span>Tập vẽ chữ Hán (đếm số nét — không chấm thứ tự nét tự động)</span>
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {catalog.hanzi_characters.map((ch) => (
                    <button
                      key={ch.character}
                      onClick={() => setSelectedHanzi(ch)}
                      className={`min-w-[2.25rem] min-h-[2.25rem] px-2 py-1 rounded-md font-hanzi font-bold text-sm border transition inline-flex items-center justify-center ${
                        selectedHanzi.character === ch.character
                          ? "bg-[#CCFBF1] dark:bg-amber-500 text-[#0F766E] dark:text-slate-950 border-[#14B8A6] dark:border-amber-400"
                          : "bg-[#F8FAFC] dark:bg-slate-950 text-[#0F172A] dark:text-slate-300 border-[#CBD5E1] dark:border-slate-800"
                      }`}
                    >
                      {ch.character}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
                <div className="flex flex-col items-center space-y-2">
                  <canvas
                    ref={canvasRef}
                    width={210}
                    height={210}
                    onMouseDown={startStroke}
                    onMouseMove={moveStroke}
                    onMouseUp={endStroke}
                    onMouseLeave={endStroke}
                    className="rounded-xl bg-slate-950 cursor-crosshair border border-slate-800 shadow-inner max-w-full"
                  />
                  <div className="flex items-center justify-between w-full text-xs text-slate-600 dark:text-slate-400 px-1">
                    <span>
                      Số nét đã vẽ:{" "}
                      <strong className="text-amber-700 dark:text-amber-300">{strokesDrawn}</strong> /{" "}
                      {selectedHanzi.stroke_count}
                    </span>
                    <button
                      onClick={() => {
                        resetCanvasGrid();
                        setStrokesDrawn(0);
                        setStrokeEvalResult(null);
                      }}
                      className="text-slate-700 dark:text-slate-300 hover:underline font-medium"
                    >
                      Xóa bảng
                    </button>
                  </div>
                </div>

                <div className="space-y-2 text-xs">
                  <div className="font-hanzi text-xl font-bold text-[#0F172A] dark:text-white leading-snug">
                    {selectedHanzi.character} ({selectedHanzi.pinyin}) — Hán-Việt:{" "}
                    <span className="text-amber-700 dark:text-amber-300">
                      {selectedHanzi.sino_vietnamese}
                    </span>
                  </div>
                  <div className="text-slate-700 dark:text-slate-300">
                    Nghĩa: <strong>{selectedHanzi.meaning_vi}</strong> • Bộ thủ:{" "}
                    {selectedHanzi.radical}
                  </div>
                  <div className="text-[11px] font-semibold text-amber-700 dark:text-amber-300/90">
                    {selectedHanzi.hsk3_band} ↔ {selectedHanzi.hsk2_level}
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#F8FAFC] dark:bg-slate-950 border border-stone-200 dark:border-slate-800 max-h-36 overflow-y-auto space-y-1">
                    <div className="font-semibold text-slate-800 dark:text-slate-300">
                      Tham khảo thứ tự {selectedHanzi.stroke_count} nét chuẩn:
                    </div>
                    {selectedHanzi.stroke_names_ordered.map((st) => (
                      <div key={st} className="text-[11px] text-slate-600 dark:text-slate-400">
                        {st}
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap sm:flex-nowrap gap-2">
                <button
                  type="button"
                  disabled={strokesDrawn === 0}
                  onClick={() => void handleEvaluateHanzi()}
                  className="flex-1 px-3 py-2.5 rounded-md bg-[#0F766E] hover:bg-teal-800 disabled:opacity-50 text-white font-bold text-xs transition"
                >
                  Ghi nhận số nét đã vẽ ({strokesDrawn}/{selectedHanzi.stroke_count})
                </button>
              </div>

              {strokeEvalResult && (
                <div className="p-3.5 rounded-xl bg-slate-950 border border-amber-500/40 text-xs space-y-1">
                  <div className="font-bold text-white flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    Đã ghi nhận số nét: {strokeEvalResult.strokes_drawn}/{strokeEvalResult.expected_strokes} nét (+
                    {strokeEvalResult.xp_awarded} XP)
                  </div>
                  <p className="text-slate-300">
                    Lưu ý: Hệ thống chỉ đếm số nét vẽ trên canvas, không chấm thứ tự nét hay nhận dạng nét viết tự động.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
