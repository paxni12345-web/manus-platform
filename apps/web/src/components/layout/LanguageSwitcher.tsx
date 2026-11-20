/**
 * Interface language switcher toggling between Thai (`th`, default) and English (`en`).
 *
 * Purpose: Update ui-store locale, document `<html lang>`, cookie preference, and user profile when logged in.
 * Constraints: Zero `any`, ADR-009 Thai default / English parity, < 120 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Globe } from "lucide-react";

import { LOCALES, LOCALE_COOKIE_NAME, LOCALE_META, type Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";

export interface LanguageSwitcherProps {
  readonly className?: string;
  readonly onLocaleChange?: (locale: Locale) => void;
}

/** Persist selected locale into cookie and update `<html lang>` attribute. */
export function applyLocalePreference(locale: Locale): void {
  if (typeof document !== "undefined") {
    document.documentElement.lang = locale;
    document.cookie = `${LOCALE_COOKIE_NAME}=${locale}; Path=/; Max-Age=31536000; SameSite=Lax`;
  }
}

/** Accessible 2-locale segmented toggle supporting Thai (`th`) and English (`en`). */
export function LanguageSwitcher({ className, onLocaleChange }: LanguageSwitcherProps) {
  const locale = useUiStore((state) => state.locale);
  const setLocale = useUiStore((state) => state.setLocale);
  const authStatus = useAuthStore((state) => state.status);

  const handleSelect = (nextLocale: Locale) => {
    if (nextLocale === locale) return;
    setLocale(nextLocale);
    applyLocalePreference(nextLocale);
    onLocaleChange?.(nextLocale);

    if (authStatus === "authenticated") {
      void apiClient.updateMe({ locale: nextLocale }).catch(() => undefined);
    }
  };

  return (
    <div
      role="group"
      aria-label={t("settings.languageLabel", locale)}
      className={clsx(
        "inline-flex items-center gap-0.5 rounded-md border border-border bg-surface p-0.5",
        className,
      )}
    >
      <Globe className="mx-1.5 h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
      {LOCALES.map((item) => {
        const active = locale === item;
        const meta = LOCALE_META[item];
        const shortLabel = item === "th" ? meta.nativeName : "EN";
        return (
          <button
            key={item}
            type="button"
            onClick={() => handleSelect(item)}
            aria-label={meta.nativeName}
            aria-pressed={active}
            lang={item}
            className={clsx(
              "inline-flex h-7 items-center rounded-sm px-2 text-xs font-medium transition-colors",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
              active
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-text-muted hover:bg-surface-elevated hover:text-text",
            )}
          >
            {shortLabel}
          </button>
        );
      })}
    </div>
  );
}
