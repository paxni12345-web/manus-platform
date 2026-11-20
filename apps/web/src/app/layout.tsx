/**
 * Next.js App Router root layout setting document language, global CSS, metadata, and AppShell.
 *
 * Purpose: Read initial locale (`th` default) on the server and wrap all routes inside AppShell providers.
 * Constraints: Zero `any`, zero inline scripts violating strict CSP, < 80 LOC.
 */

import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import type { ReactNode } from "react";

import { AppShell } from "@/components/layout/AppShell";
import {
  DEFAULT_LOCALE,
  isLocale,
  LOCALE_COOKIE_NAME,
  resolvePreferredLocale,
  type Locale,
} from "@/i18n/config";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Manus Platform",
    template: "%s · Manus Platform",
  },
  description: "Autonomous AI agent platform with isolated per-task sandbox workspace",
};

interface RootLayoutProps {
  readonly children: ReactNode;
}

/** Server root layout resolving request locale (`th` default) before hydrating AppShell. */
export default async function RootLayout({ children }: RootLayoutProps) {
  const cookieStore = await cookies();
  const headerStore = await headers();

  const cookieLocale = cookieStore.get(LOCALE_COOKIE_NAME)?.value;
  const headerLocale = headerStore.get("x-locale");
  const acceptLanguage = headerStore.get("accept-language");

  let initialLocale: Locale = DEFAULT_LOCALE;
  if (isLocale(cookieLocale)) {
    initialLocale = cookieLocale;
  } else if (isLocale(headerLocale)) {
    initialLocale = headerLocale;
  } else {
    initialLocale = resolvePreferredLocale(acceptLanguage, cookieLocale);
  }

  return (
    <html lang={initialLocale} suppressHydrationWarning>
      <body className="min-h-screen bg-bg font-sans text-text antialiased">
        <AppShell initialLocale={initialLocale}>{children}</AppShell>
      </body>
    </html>
  );
}
