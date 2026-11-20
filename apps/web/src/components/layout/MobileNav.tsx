/**
 * Mobile bottom navigation tab bar switching between Chat, Computer, and Plan panes.
 *
 * Purpose: Keep primary workspace panes accessible on narrow viewports (< 768px) without horizontal overflow.
 * Constraints: Zero `any`, WAI-ARIA `role="tablist"` + Arrow/Home/End keyboard navigation, < 130 LOC.
 */

"use client";

import { clsx } from "clsx";
import { ListChecks, MessageSquare, Monitor } from "lucide-react";
import { useRef, useState, type KeyboardEvent } from "react";

import type { Locale } from "@/i18n/config";
import { useUiStore } from "@/stores/ui-store";

export type MobilePane = "chat" | "computer" | "plan";

const MOBILE_PANES: readonly MobilePane[] = ["chat", "computer", "plan"];

const PANE_LABELS: Readonly<Record<MobilePane, Readonly<Record<Locale, string>>>> = {
  chat: { th: "แชท", en: "Chat" },
  computer: { th: "คอมพิวเตอร์", en: "Computer" },
  plan: { th: "แผนงาน", en: "Plan" },
};

const PANE_ICONS: Readonly<Record<MobilePane, typeof MessageSquare>> = {
  chat: MessageSquare,
  computer: Monitor,
  plan: ListChecks,
};

export interface MobileNavProps {
  readonly activeTab?: MobilePane;
  readonly defaultTab?: MobilePane;
  readonly onTabChange?: (tab: MobilePane) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Accessible bottom tab bar for mobile workspace navigation (`role="tablist"`). */
export function MobileNav({
  activeTab: controlledTab,
  defaultTab = "chat",
  onTabChange,
  locale: localeProp,
  className,
}: MobileNavProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;
  const [uncontrolledTab, setUncontrolledTab] = useState<MobilePane>(defaultTab);
  const tabRefs = useRef<Partial<Record<MobilePane, HTMLButtonElement | null>>>({});

  const activeTab = controlledTab ?? uncontrolledTab;

  const selectTab = (pane: MobilePane) => {
    if (controlledTab === undefined) {
      setUncontrolledTab(pane);
    }
    onTabChange?.(pane);
  };

  const handleKeyDown = (index: number, event: KeyboardEvent<HTMLButtonElement>) => {
    let nextIndex = -1;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % MOBILE_PANES.length;
    if (event.key === "ArrowLeft") {
      nextIndex = (index - 1 + MOBILE_PANES.length) % MOBILE_PANES.length;
    }
    if (event.key === "Home") nextIndex = 0;
    if (event.key === "End") nextIndex = MOBILE_PANES.length - 1;

    if (nextIndex < 0) return;
    const nextPane = MOBILE_PANES[nextIndex];
    if (!nextPane) return;

    event.preventDefault();
    selectTab(nextPane);
    tabRefs.current[nextPane]?.focus();
  };

  const navLabel = locale === "th" ? "สลับมุมมองมือถือ" : "Mobile workspace tabs";

  return (
    <nav
      aria-label={navLabel}
      className={clsx(
        "fixed inset-x-0 bottom-0 z-30 border-t border-border bg-surface/95 backdrop-blur md:hidden",
        className,
      )}
    >
      <div
        role="tablist"
        aria-label={navLabel}
        aria-orientation="horizontal"
        className="mx-auto grid h-14 max-w-md grid-cols-3"
      >
        {MOBILE_PANES.map((pane, index) => {
          const Icon = PANE_ICONS[pane];
          const selected = activeTab === pane;
          const label = PANE_LABELS[pane][locale];

          return (
            <button
              key={pane}
              ref={(node) => {
                tabRefs.current[pane] = node;
              }}
              type="button"
              role="tab"
              aria-selected={selected}
              tabIndex={selected ? 0 : -1}
              onClick={() => selectTab(pane)}
              onKeyDown={(event) => handleKeyDown(index, event)}
              className={clsx(
                "flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent",
                selected ? "text-primary" : "text-text-muted hover:text-text",
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}
