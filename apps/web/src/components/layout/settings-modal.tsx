"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import {
  Check,
  Moon,
  Sun,
  X,
  Settings,
  User,
} from "lucide-react";
import { useApp } from "@/context/app-context";
import { cn } from "@/lib/utils";

export function SettingsModal() {
  const {
    user,
    theme,
    setTheme,
    isSettingsOpen,
    setIsSettingsOpen,
  } = useApp();

  // Close on ESC key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setIsSettingsOpen(false);
      }
    };
    if (isSettingsOpen) {
      window.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isSettingsOpen, setIsSettingsOpen]);

  if (!isSettingsOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/50 backdrop-blur-sm transition-opacity"
        onClick={() => setIsSettingsOpen(false)}
      />

      {/* Modal Card - Spacious & Clean */}
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-modal-title"
        className="relative z-10 w-full max-w-lg overflow-hidden rounded-xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xl transition-all"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-stone-200 dark:border-slate-800 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-stone-100 dark:bg-slate-800 text-[#0F766E] dark:text-teal-400 border border-stone-200 dark:border-slate-700">
              <Settings className="h-4 w-4" />
            </div>
            <div>
              <h2
                id="settings-modal-title"
                className="text-base font-bold leading-tight text-slate-900 dark:text-white"
              >
                Cài đặt & Giao diện
              </h2>
              <p className="text-xs text-stone-500 dark:text-slate-400 mt-0.5">
                Chế độ giao diện & Tài khoản học viên
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setIsSettingsOpen(false)}
            aria-label="Đóng cài đặt"
            className="flex h-8 w-8 items-center justify-center rounded-md border border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950 text-stone-500 hover:text-slate-900 dark:hover:text-white transition"
            title="Đóng (ESC)"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 space-y-5">
          {/* User Profile Row */}
          <div className="flex items-center justify-between gap-3 rounded-xl border border-stone-200 dark:border-slate-800 bg-stone-50/80 dark:bg-slate-950/60 px-4 py-3.5">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#0F766E] text-sm font-bold text-white shadow-none">
                {(user?.full_name || "L").charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-slate-900 dark:text-slate-100">
                    {user?.full_name || "Learner"}
                  </span>
                  <span className="rounded-md bg-emerald-500/15 border border-emerald-500/25 px-2 py-0.5 text-[11px] font-bold text-emerald-700 dark:text-emerald-400 shrink-0">
                    Online
                  </span>
                </div>
                <div className="truncate text-xs text-stone-500 dark:text-slate-400 mt-0.5">
                  {user?.email || ""}
                </div>
              </div>
            </div>

            <Link
              href="/login"
              onClick={() => setIsSettingsOpen(false)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-800 px-3.5 py-2 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-stone-100 transition shadow-none shrink-0 whitespace-nowrap"
            >
              <User className="h-3.5 w-3.5 shrink-0" />
              <span>Đổi tài khoản</span>
            </Link>
          </div>

          {/* Theme Mode Selector (Light & Dark) */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400 mb-2">
              Chế độ nền (Theme Mode)
            </label>
            <div className="grid grid-cols-2 gap-3">
              {/* Light Mode */}
              <button
                type="button"
                onClick={() => setTheme("light")}
                className={cn(
                  "flex items-center justify-between rounded-xl border px-4 py-3 text-left transition",
                  theme === "light"
                    ? "border-[#0F766E] bg-[#F0FDF4] dark:bg-teal-950/40 text-[#0F766E] dark:text-teal-300 font-bold"
                    : "border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950 text-slate-600 dark:text-slate-400 hover:border-stone-300"
                )}
              >
                <div className="flex items-center gap-2.5">
                  <Sun className="h-4 w-4 text-amber-500 shrink-0" />
                  <span className="text-sm">Nền Sáng (Light)</span>
                </div>
                {theme === "light" && (
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#0F766E] text-white shrink-0">
                    <Check className="h-3 w-3 stroke-[3]" />
                  </span>
                )}
              </button>

              {/* Dark Mode */}
              <button
                type="button"
                onClick={() => setTheme("dark")}
                className={cn(
                  "flex items-center justify-between rounded-xl border px-4 py-3 text-left transition",
                  theme === "dark"
                    ? "border-[#0F766E] bg-slate-900 text-white font-bold"
                    : "border-stone-200 dark:border-slate-800 bg-stone-50 dark:bg-slate-950 text-slate-600 dark:text-slate-400 hover:border-stone-300"
                )}
              >
                <div className="flex items-center gap-2.5">
                  <Moon className="h-4 w-4 text-slate-400 shrink-0" />
                  <span className="text-sm">Nền Tối (Dark)</span>
                </div>
                {theme === "dark" && (
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#0F766E] text-white shrink-0">
                    <Check className="h-3 w-3 stroke-[3]" />
                  </span>
                )}
              </button>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end border-t border-stone-200 dark:border-slate-800 px-6 py-3.5 bg-stone-50/60 dark:bg-slate-950/40">
          <button
            type="button"
            onClick={() => setIsSettingsOpen(false)}
            className="w-full rounded-md bg-[#0F766E] hover:bg-teal-800 py-2.5 text-sm font-bold text-white shadow-none transition"
          >
            Đóng & Áp dụng
          </button>
        </div>
      </div>
    </div>
  );
}
