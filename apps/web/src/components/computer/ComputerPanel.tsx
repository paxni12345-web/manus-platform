/**
 * Right-pane Manus ComputerPanel hosting Terminal, Browser, Files, and Preview tabs with smart auto-switching.
 *
 * Purpose: Follow active tool calls automatically unless the user manually switches tabs (auto-switch pause/resume).
 * Constraints: Zero `any`, accessible WAI-ARIA tabs, slot-compatible with B33/B36, < 220 LOC.
 */

"use client";

import type { FileRef, TaskStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { Eye, FolderOpen, Globe, Monitor, Play, Terminal } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";

import { BrowserView } from "@/components/computer/BrowserView";
import { FilesView } from "@/components/computer/FilesView";
import { PreviewView } from "@/components/computer/PreviewView";
import { TerminalView } from "@/components/computer/TerminalView";
import { Button } from "@/components/ui/Button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { Locale } from "@/i18n/config";
import type { ToolCallEntry } from "@/lib/event-reducer";
import { isFeatureEnabled } from "@/lib/feature-flags";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { type ComputerTab, useUiStore } from "@/stores/ui-store";

export interface ComputerPanelProps {
  readonly locale?: Locale;
  readonly taskStatus?: TaskStatus;
  readonly onSelectFile?: (file: FileRef) => void;
  readonly terminalSlot?: ReactNode;
  readonly browserSlot?: ReactNode;
  readonly filesSlot?: ReactNode;
  readonly previewSlot?: ReactNode;
  readonly takeoverSlot?: ReactNode;
  readonly headerExtra?: ReactNode;
  readonly footerSlot?: ReactNode;
  readonly className?: string;
}

const STATUS_BADGE_STYLE: Readonly<Record<TaskStatus, string>> = {
  queued: "border-border bg-surface text-text-muted",
  running: "border-info/40 bg-info/10 text-info",
  waiting_user: "border-warning/40 bg-warning/10 text-warning",
  done: "border-success/40 bg-success/10 text-success",
  failed: "border-danger/40 bg-danger/10 text-danger",
  cancelled: "border-border bg-surface text-text-muted",
};

/** Map an agent tool name to the corresponding ComputerPanel tab. */
export function mapToolToComputerTab(toolName: string): ComputerTab | null {
  if (/^browser/i.test(toolName)) return "browser";
  if (/^(expose_port|preview)/i.test(toolName)) return "preview";
  if (/^(file_|read_file|write_file|edit_file|list_files|delete_file|search_files)/i.test(toolName)) {
    return "files";
  }
  if (/^(shell|terminal|bash|exec|python|run_command|code)/i.test(toolName)) {
    return "terminal";
  }
  return null;
}

function findAutoTarget(
  toolCalls: readonly ToolCallEntry[],
): { readonly key: string; readonly tab: ComputerTab } | null {
  for (let i = toolCalls.length - 1; i >= 0; i -= 1) {
    const call = toolCalls[i];
    if (!call || call.status !== "running") continue;
    const tab = mapToolToComputerTab(call.tool);
    if (tab) return { key: `${call.stepId}:${tab}`, tab };
  }
  for (let i = toolCalls.length - 1; i >= 0; i -= 1) {
    const call = toolCalls[i];
    if (!call) continue;
    const tab = mapToolToComputerTab(call.tool);
    if (tab) return { key: `${call.stepId}:${tab}`, tab };
  }
  return null;
}

function isComputerTab(value: string): value is ComputerTab {
  return value === "terminal" || value === "browser" || value === "files" || value === "preview";
}

/** Integrated computer workspace panel with tool auto-switching and manual override toggle. */
export function ComputerPanel({
  locale: localeProp,
  taskStatus: taskStatusProp,
  onSelectFile,
  terminalSlot,
  browserSlot,
  filesSlot,
  previewSlot,
  takeoverSlot,
  headerExtra,
  footerSlot,
  className,
}: ComputerPanelProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const computerTab = useUiStore((s) => s.computerTab);
  const setComputerTab = useUiStore((s) => s.setComputerTab);
  const storeStatus = useTaskStore((s) => s.execution.status);
  const toolCalls = useTaskStore((s) => s.execution.toolCalls);
  const replayMode = useTaskStore((s) => s.replayMode);

  const locale = localeProp ?? storeLocale;
  const status = taskStatusProp ?? storeStatus;

  const [manualOverride, setManualOverride] = useState(false);
  const lastHandledKeyRef = useRef<string | null>(null);
  const autoTarget = useMemo(() => findAutoTarget(toolCalls), [toolCalls]);

  useEffect(() => {
    if (manualOverride || !autoTarget) return;
    if (lastHandledKeyRef.current === autoTarget.key) return;
    lastHandledKeyRef.current = autoTarget.key;
    setComputerTab(autoTarget.tab);
  }, [autoTarget, manualOverride, setComputerTab]);

  const handleUserTabChange = (nextValue: string): void => {
    if (!isComputerTab(nextValue)) return;
    setManualOverride(true);
    setComputerTab(nextValue);
  };

  const handleResumeAutoSwitch = (): void => {
    setManualOverride(false);
    if (autoTarget) {
      lastHandledKeyRef.current = autoTarget.key;
      setComputerTab(autoTarget.tab);
    }
  };

  return (
    <section
      aria-label={t("computer.title", locale)}
      className={clsx(
        "flex h-full min-h-0 flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm",
        className,
      )}
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface-elevated/80 px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <Monitor className="h-4 w-4 text-primary" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-text">{t("computer.title", locale)}</h2>
          <span
            className={clsx(
              "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium",
              STATUS_BADGE_STYLE[status],
            )}
          >
            {t(`task.status.${status}`, locale)}
          </span>
          {replayMode === "replay" && (
            <span className="rounded-full border border-warning/40 bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">
              {t("computer.timeline.replayMode", locale)}
            </span>
          )}
        </div>
        {headerExtra && <div className="flex items-center gap-2">{headerExtra}</div>}
      </header>

      {manualOverride && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 border-b border-warning/30 bg-warning/10 px-3.5 py-1.5 text-xs text-text"
        >
          <span>{t("computer.autoSwitchPaused", locale)}</span>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={handleResumeAutoSwitch}
            leftIcon={<Play className="h-3 w-3" aria-hidden="true" />}
          >
            {t("computer.resumeAutoSwitch", locale)}
          </Button>
        </div>
      )}

      <Tabs
        value={computerTab}
        onValueChange={handleUserTabChange}
        className="flex min-h-0 flex-1 flex-col"
      >
        <TabsList className="border-b border-border bg-surface px-3 pt-1.5" aria-label={t("computer.title", locale)}>
          <TabsTrigger value="terminal">
            <span className="inline-flex items-center gap-1.5">
              <Terminal className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("computer.tabs.terminal", locale)}</span>
            </span>
          </TabsTrigger>
          <TabsTrigger value="browser">
            <span className="inline-flex items-center gap-1.5">
              <Globe className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("computer.tabs.browser", locale)}</span>
            </span>
          </TabsTrigger>
          <TabsTrigger value="files">
            <span className="inline-flex items-center gap-1.5">
              <FolderOpen className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("computer.tabs.files", locale)}</span>
            </span>
          </TabsTrigger>
          <TabsTrigger value="preview">
            <span className="inline-flex items-center gap-1.5">
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{t("computer.tabs.preview", locale)}</span>
            </span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="terminal" className="min-h-0 flex-1 overflow-auto p-3">
          {terminalSlot ?? <TerminalView locale={locale} className="h-full" />}
        </TabsContent>
        <TabsContent value="browser" className="min-h-0 flex-1 overflow-auto p-3">
          {isFeatureEnabled("takeover") && takeoverSlot ? (
            <div className="flex h-full flex-col gap-2">
              {takeoverSlot}
              <div className="min-h-0 flex-1">{browserSlot ?? <BrowserView locale={locale} className="h-full" />}</div>
            </div>
          ) : (
            browserSlot ?? <BrowserView locale={locale} className="h-full" />
          )}
        </TabsContent>
        <TabsContent value="files" className="min-h-0 flex-1 overflow-auto p-3">
          {filesSlot ?? <FilesView locale={locale} onSelectFile={onSelectFile} className="h-full" />}
        </TabsContent>
        <TabsContent value="preview" className="min-h-0 flex-1 overflow-auto p-3">
          {previewSlot ?? <PreviewView locale={locale} className="h-full" />}
        </TabsContent>
      </Tabs>

      {footerSlot}
    </section>
  );
}
