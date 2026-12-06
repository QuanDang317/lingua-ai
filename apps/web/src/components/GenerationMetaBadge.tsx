"use client";

import React from "react";
import { GenerationMeta } from "@/types";

interface GenerationMetaBadgeProps {
  meta?: GenerationMeta | null;
}

/** Displays honest AI generation metadata (model + latency/cache) when returned by the backend. */
export function GenerationMetaBadge({ meta }: GenerationMetaBadgeProps) {
  if (!meta) return null;

  const modelLabel = meta.model_name || meta.model || meta.provider || "gemini";
  const tokenInfo = meta.total_tokens ? ` • ${meta.total_tokens} tokens` : "";

  return (
    <span
      title={`Provider: ${meta.provider}${tokenInfo}`}
      className="inline-flex items-center gap-1.5 rounded-md border border-teal-600/25 bg-[#F0FDF4] dark:bg-teal-950/60 px-2 py-0.5 text-[11px] font-medium text-[#0F766E] dark:text-teal-300"
    >
      <span className="font-mono">{modelLabel}</span>
      <span aria-hidden="true">•</span>
      <span>
        {meta.cached ? `Cache (${meta.latency_ms}ms)` : `${meta.latency_ms}ms`}
      </span>
    </span>
  );
}
