/**
 * Client application shell hosting providers, responsive Sidebar + TopBar + main + MobileNav chrome.
 *
 * Purpose: Wrap pages with QueryClient, NextIntlClientProvider, ToastProvider, and skip-to-content layout.
 * Constraints: Zero `any`, SSR-safe locale initialization (`th` default), < 180 LOC.
 */

"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { NextIntlClientProvider } from "next-intl";
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

import { MobileNav, type MobilePane } from "@/components/layout/MobileNav";
import { Sidebar } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";
import { ToastProvider } from "@/components/ui/Toast";
import { DEFAULT_LOCALE, type Locale } from "@/i18n/config";
import { getMessages, t } from "@/lib/i18n";
import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";

interface MobilePaneContextValue {
  readonly mobilePane: MobilePane;
  readonly setMobilePane: (pane: MobilePane) => void;
}

const MobilePaneContext = createContext<MobilePaneContextValue>({
  mobilePane: "chat",
  setMobilePane: () => undefined,
});

const CHROMELESS_PREFIXES = ["/login", "/signup", "/callback", "/share/"] as const;

export interface AppShellProps {
  readonly children: ReactNode;
  readonly initialLocale?: Locale;
  readonly hideChrome?: boolean;
}

/** Read and update the active mobile pane (`chat` | `computer` | `plan`) inside AppShell. */
export function useMobilePane(): MobilePaneContextValue {
  return useContext(MobilePaneContext);
}

/** Root client provider & responsive layout chrome wrapping application routes. */
export function AppShell({
  children,
  initialLocale = DEFAULT_LOCALE,
  hideChrome: hideChromeProp,
}: AppShellProps) {
  const pathname = usePathname() ?? "/";
  const locale = useUiStore((state) => state.locale);
  const setLocale = useUiStore((state) => state.setLocale);
  const syncFromSession = useAuthStore((state) => state.syncFromSession);

  const [localeSynced, setLocaleSynced] = useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [mobilePane, setMobilePane] = useState<MobilePane>("chat");
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  const effectiveLocale = localeSynced ? locale : initialLocale;

  useEffect(() => {
    setLocale(initialLocale);
    setLocaleSynced(true);
  }, [initialLocale, setLocale]);

  useEffect(() => {
    syncFromSession();
  }, [syncFromSession]);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = effectiveLocale;
    }
  }, [effectiveLocale]);

  const isChromeless =
    hideChromeProp ?? CHROMELESS_PREFIXES.some((prefix) => pathname.startsWith(prefix));

  const messages = getMessages(effectiveLocale);

  return (
    <QueryClientProvider client={queryClient}>
      <NextIntlClientProvider locale={effectiveLocale} messages={messages}>
        <ToastProvider>
          <MobilePaneContext.Provider value={{ mobilePane, setMobilePane }}>
            <a
              href="#main-content"
              className="sr-only z-50 rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:outline-none focus:ring-2 focus:ring-accent"
            >
              {t("nav.skipToContent", effectiveLocale)}
            </a>

            {isChromeless ? (
              <main id="main-content" tabIndex={-1} className="min-h-screen focus:outline-none">
                {children}
              </main>
            ) : (
              <div className="flex h-screen w-full overflow-hidden bg-bg text-text">
                <Sidebar
                  locale={effectiveLocale}
                  mobileOpen={mobileDrawerOpen}
                  onMobileClose={() => setMobileDrawerOpen(false)}
                />

                <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
                  <TopBar
                    locale={effectiveLocale}
                    onOpenMobileMenu={() => setMobileDrawerOpen(true)}
                  />

                  <main
                    id="main-content"
                    tabIndex={-1}
                    data-mobile-pane={mobilePane}
                    className="min-w-0 flex-1 overflow-y-auto pb-16 focus:outline-none md:pb-0"
                  >
                    {children}
                  </main>
                </div>

                <MobileNav
                  locale={effectiveLocale}
                  activeTab={mobilePane}
                  onTabChange={setMobilePane}
                />
              </div>
            )}
          </MobilePaneContext.Provider>
        </ToastProvider>
      </NextIntlClientProvider>
    </QueryClientProvider>
  );
}
