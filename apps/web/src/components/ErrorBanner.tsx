"use client";

import React from "react";
import { AlertCircle, RefreshCw } from "lucide-react";

interface ErrorBannerProps {
  title: string;
  message?: string | null;
  onRetry?: () => void;
  retryLabel?: string;
}

/** Accessible, theme-aware error alert banner with optional retry action. */
export function ErrorBanner({
  title,
  message,
  onRetry,
  retryLabel = "Thử lại",
}: ErrorBannerProps) {
  return (
    <div
      role="alert"
      className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 rounded-xl border border-rose-300 dark:border-rose-500/30 bg-rose-50 dark:bg-rose-950/30 p-5 text-rose-900 dark:text-rose-200"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400 mt-0.5" />
        <div>
          <h2 className="text-sm font-bold">{title}</h2>
          {message && (
            <p className="mt-1 text-xs text-rose-700 dark:text-rose-300">
              {message}
            </p>
          )}
        </div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center justify-center gap-1.5 rounded-md bg-[#0F766E] hover:bg-teal-800 px-3.5 py-2 text-xs font-bold text-white transition shrink-0"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>{retryLabel}</span>
        </button>
      )}
    </div>
  );
}
