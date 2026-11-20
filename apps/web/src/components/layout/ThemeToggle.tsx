/**
 * Theme switcher cycling or selecting Light, Dark, and System appearance modes.
 *
 * Purpose: Persist theme preference cleanly in ui-store and sync Tailwind's root `.dark` class.
 * Constraints: Zero `any`, accessible toggle buttons with aria-pressed, < 150 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Monitor, Moon, Sun } from "lucide-react";
import { useEffect } from "react";

import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useUiStore, type ThemeMode } from "@/stores/ui-store";

export const THEME_STORAGE_KEY = "manus_theme";

const THEME_OPTIONS: ReadonlyArray<{
  readonly mode: ThemeMode;
  readonly icon: typeof Sun;
}> = [
  { mode: "light", icon: Sun },
  { mode: "dark", icon: Moon },
  { mode: "system", icon: Monitor },
];

export interface ThemeToggleProps {
  readonly locale?: Locale;
  readonly className?: string;
}

/** Resolve whether `.dark` should be active for a given ThemeMode. */
export function resolveIsDarkTheme(mode: ThemeMode): boolean {
  if (mode === "dark") return true;
  if (mode === "light") return false;
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return true;
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

/** Apply theme class onto `<html>` and persist preference in non-secret UI storage. */
export function applyThemePreference(mode: ThemeMode, persist = true): void {
  if (typeof document !== "undefined") {
    document.documentElement.classList.toggle("dark", resolveIsDarkTheme(mode));
    document.documentElement.dataset.theme = mode;
  }
  if (persist && typeof window !== "undefined") {
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, mode);
    } catch {
      // Ignore storage quota or restricted-mode errors cleanly.
    }
  }
}

/** Read previously stored UI theme preference without throwing in SSR/private mode. */
export function readStoredThemePreference(): ThemeMode | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (raw === "light" || raw === "dark" || raw === "system") {
      return raw;
    }
  } catch {
    return null;
  }
  return null;
}

/** Accessible 3-way theme mode selector synced with ui-store and prefers-color-scheme. */
export function ThemeToggle({ locale: localeProp, className }: ThemeToggleProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const theme = useUiStore((state) => state.theme);
  const setTheme = useUiStore((state) => state.setTheme);
  const locale = localeProp ?? storeLocale;

  useEffect(() => {
    const stored = readStoredThemePreference();
    const initial = stored ?? useUiStore.getState().theme;
    if (stored && stored !== useUiStore.getState().theme) {
      setTheme(stored);
    }
    applyThemePreference(initial, false);
  }, [setTheme]);

  useEffect(() => {
    applyThemePreference(theme, false);
    if (theme !== "system" || typeof window === "undefined" || !window.matchMedia) {
      return;
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const handleChange = () => applyThemePreference("system", false);
    media.addEventListener("change", handleChange);
    return () => media.removeEventListener("change", handleChange);
  }, [theme]);

  const handleSelect = (mode: ThemeMode) => {
    setTheme(mode);
    applyThemePreference(mode, true);
  };

  return (
    <div
      role="group"
      aria-label={t("settings.themeLabel", locale)}
      className={clsx(
        "inline-flex items-center rounded-md border border-border bg-surface p-0.5",
        className,
      )}
    >
      {THEME_OPTIONS.map(({ mode, icon: Icon }) => {
        const active = theme === mode;
        const label = t(`common.theme.${mode}`, locale);
        return (
          <button
            key={mode}
            type="button"
            onClick={() => handleSelect(mode)}
            aria-label={label}
            aria-pressed={active}
            title={label}
            className={clsx(
              "inline-flex h-7 w-7 items-center justify-center rounded-sm transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
              active
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-text-muted hover:bg-surface-elevated hover:text-text",
            )}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        );
      })}
    </div>
  );
}
