/**
 * Reactive theme hook synchronizing ui-store, root `.dark` class, and system color scheme.
 *
 * Purpose: Provide imperative and reactive light/dark/system theme control across pages and settings.
 * Constraints: Zero `any`, non-secret UI localStorage preference (`manus_theme`), < 110 LOC.
 */

"use client";

import { useCallback, useEffect, useState } from "react";

import { useUiStore, type ThemeMode } from "@/stores/ui-store";

export const THEME_PREFERENCE_KEY = "manus_theme";

export type ResolvedTheme = "light" | "dark";

export interface UseThemeResult {
  readonly theme: ThemeMode;
  readonly resolvedTheme: ResolvedTheme;
  readonly isDark: boolean;
  readonly setTheme: (mode: ThemeMode) => void;
  readonly toggleTheme: () => void;
}

function resolveSystemTheme(): ResolvedTheme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "light";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function resolveThemeMode(mode: ThemeMode): ResolvedTheme {
  return mode === "system" ? resolveSystemTheme() : mode;
}

function syncRootThemeDom(mode: ThemeMode, resolved: ResolvedTheme): void {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle("dark", resolved === "dark");
  document.documentElement.dataset.theme = mode;
}

/** Manage light/dark/system theme state, OS listener, and root DOM class synchronization. */
export function useTheme(): UseThemeResult {
  const theme = useUiStore((state) => state.theme);
  const storeSetTheme = useUiStore((state) => state.setTheme);
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(() => resolveThemeMode(theme));

  useEffect(() => {
    const nextResolved = resolveThemeMode(theme);
    setResolvedTheme(nextResolved);
    syncRootThemeDom(theme, nextResolved);

    if (theme !== "system" || typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }

    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const handleChange = (): void => {
      const updated = resolveSystemTheme();
      setResolvedTheme(updated);
      syncRootThemeDom("system", updated);
    };
    media.addEventListener("change", handleChange);
    return () => media.removeEventListener("change", handleChange);
  }, [theme]);

  const setTheme = useCallback(
    (mode: ThemeMode) => {
      storeSetTheme(mode);
      const nextResolved = resolveThemeMode(mode);
      setResolvedTheme(nextResolved);
      syncRootThemeDom(mode, nextResolved);
      if (typeof window !== "undefined") {
        try {
          window.localStorage.setItem(THEME_PREFERENCE_KEY, mode);
        } catch {
          // Ignore storage quota or restricted-mode errors cleanly.
        }
      }
    },
    [storeSetTheme],
  );

  const toggleTheme = useCallback(() => {
    setTheme(resolvedTheme === "dark" ? "light" : "dark");
  }, [resolvedTheme, setTheme]);

  return {
    theme,
    resolvedTheme,
    isDark: resolvedTheme === "dark",
    setTheme,
    toggleTheme,
  };
}
