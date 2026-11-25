/**
 * Client context provider synchronizing `dir="rtl" | "ltr"` for internationalized UI trees.
 *
 * Purpose: Wrap components or routes so switching to `ar` immediately sets RTL attributes.
 * Constraints: Zero `any`, SSR-safe guard on `document`, < 70 LOC.
 */

"use client";

import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  type ReactNode,
} from "react";

import { getTextDirection, isRtlLocale, type TextDirection } from "@/i18n/rtl";

export interface RtlContextValue {
  readonly locale: string;
  readonly dir: TextDirection;
  readonly isRtl: boolean;
}

const RtlContext = createContext<RtlContextValue>({
  locale: "th",
  dir: "ltr",
  isRtl: false,
});

export interface RtlProviderProps {
  readonly locale: string;
  readonly children: ReactNode;
  readonly className?: string;
  readonly syncDocument?: boolean;
}

/** Read current locale text direction (`"rtl" | "ltr"`) from `RtlProvider`. */
export function useRtl(): RtlContextValue {
  return useContext(RtlContext);
}

/** Provide reactive RTL context and sync container + document root `dir` attributes. */
export function RtlProvider({
  locale,
  children,
  className,
  syncDocument = true,
}: RtlProviderProps) {
  const dir = getTextDirection(locale);
  const isRtl = isRtlLocale(locale);

  useEffect(() => {
    if (syncDocument && typeof document !== "undefined") {
      document.documentElement.dir = dir;
      document.documentElement.lang = locale;
    }
  }, [dir, locale, syncDocument]);

  const value = useMemo<RtlContextValue>(
    () => ({ locale, dir, isRtl }),
    [locale, dir, isRtl],
  );

  return (
    <RtlContext.Provider value={value}>
      <div dir={dir} data-locale={locale} className={className}>
        {children}
      </div>
    </RtlContext.Provider>
  );
}
