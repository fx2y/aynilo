"use client";

import { useEffect, useRef, useCallback } from "react";

export interface KeyboardNavOptions {
  /** Number of items in the current list. */
  count: number;
  /** Current selected index (controlled). */
  selectedIndex: number;
  onSelectIndex: (i: number) => void;
}

/**
 * Page-level j/k keyboard navigation hook.
 * Disabled when focus is in INPUT or TEXTAREA.
 * Wire once per list-bearing page.
 */
export function useListKeyboardNav({
  count,
  selectedIndex,
  onSelectIndex,
}: KeyboardNavOptions) {
  const selectedRef = useRef(selectedIndex);
  selectedRef.current = selectedIndex;

  useEffect(() => {
    function handle(e: KeyboardEvent) {
      const tag = (document.activeElement as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") return;
      if (e.key === "j") {
        e.preventDefault();
        onSelectIndex(Math.min(selectedRef.current + 1, count - 1));
      } else if (e.key === "k") {
        e.preventDefault();
        onSelectIndex(Math.max(selectedRef.current - 1, 0));
      }
    }
    document.addEventListener("keydown", handle);
    return () => document.removeEventListener("keydown", handle);
  }, [count, onSelectIndex]);
}

/**
 * Shell-level global shortcuts hook.
 * Handles: / → open search, y → copy URL, r → reload, g+key → goto route.
 * Register once in AppShell; all checks are already disabled in input context.
 */
export function useGlobalShortcuts({
  onOpenSearch,
  onNavigate,
}: {
  onOpenSearch: () => void;
  onNavigate: (path: string) => void;
}) {
  const lastKeyRef = useRef<string>("");
  const openSearch = useCallback(onOpenSearch, [onOpenSearch]);
  const navigate = useCallback(onNavigate, [onNavigate]);

  useEffect(() => {
    function handle(e: KeyboardEvent) {
      // Ctrl+K / ⌘K handled separately in AppShell; skip here
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const tag = (document.activeElement as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA") {
        lastKeyRef.current = "";
        return;
      }

      // g+key goto sequences
      if (lastKeyRef.current === "g") {
        lastKeyRef.current = "";
        switch (e.key) {
          case "r": navigate("/runs"); return;
          case "t": navigate("/tasksets"); return;
          case "l": navigate("/leaderboard"); return;
          case "c": navigate("/compare"); return;
        }
        return;
      }

      switch (e.key) {
        case "g":
          lastKeyRef.current = "g";
          // Clear after 1s to avoid stuck state
          setTimeout(() => { lastKeyRef.current = ""; }, 1000);
          return;
        case "/":
          e.preventDefault();
          openSearch();
          break;
        case "y":
          navigator.clipboard.writeText(window.location.href).catch(() => {});
          break;
        case "r":
          window.location.reload();
          break;
      }
      lastKeyRef.current = "";
    }
    document.addEventListener("keydown", handle);
    return () => document.removeEventListener("keydown", handle);
  }, [openSearch, navigate]);
}
