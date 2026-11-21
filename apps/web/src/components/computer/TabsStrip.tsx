/**
 * Browser tabs strip for switching between open sandbox browser pages.
 *
 * Purpose: Render accessible browser tab triggers using `@/components/ui/Tabs` with optional close/new actions.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Tabs` + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { Globe, Plus, X } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/Tabs";

export interface BrowserTabInfo {
  readonly id: string;
  readonly title: string;
  readonly url: string;
}

export interface TabsStripProps {
  readonly tabs: readonly BrowserTabInfo[];
  readonly activeTabId: string;
  readonly onSelectTab: (tabId: string) => void;
  readonly onCloseTab?: (tabId: string) => void;
  readonly onNewTab?: () => void;
  readonly className?: string;
}

/** Accessible browser tab strip for multi-tab sandbox inspection. */
export function TabsStrip({
  tabs,
  activeTabId,
  onSelectTab,
  onCloseTab,
  onNewTab,
  className,
}: TabsStripProps) {
  return (
    <div
      className={twMerge(
        clsx(
          "flex items-center gap-1.5 overflow-x-auto border-b border-border bg-surface-elevated px-2 py-1.5",
          className,
        ),
      )}
    >
      <Tabs value={activeTabId} onValueChange={onSelectTab} className="min-w-0 flex-1">
        <TabsList aria-label="Browser tabs" className="border-0 bg-transparent p-0">
          {tabs.map((tab) => (
            <div key={tab.id} className="inline-flex items-center">
              <TabsTrigger
                value={tab.id}
                className="flex max-w-[12rem] items-center gap-1.5 px-2.5 py-1 text-xs"
              >
                <Globe className="h-3 w-3 shrink-0 opacity-70" aria-hidden="true" />
                <span className="truncate">{tab.title || tab.url}</span>
              </TabsTrigger>
              {onCloseTab && (
                <button
                  type="button"
                  aria-label={`Close ${tab.title || tab.url}`}
                  onClick={() => onCloseTab(tab.id)}
                  className="-ml-1 mr-1 rounded p-0.5 text-text-muted hover:bg-border/50 hover:text-text"
                >
                  <X className="h-3 w-3" aria-hidden="true" />
                </button>
              )}
            </div>
          ))}
        </TabsList>
      </Tabs>
      {onNewTab && (
        <Button
          variant="ghost"
          size="icon"
          aria-label="New browser tab"
          onClick={onNewTab}
          className="h-7 w-7 shrink-0"
        >
          <Plus className="h-3.5 w-3.5" />
        </Button>
      )}
    </div>
  );
}
