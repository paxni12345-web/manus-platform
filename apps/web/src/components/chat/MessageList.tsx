/**
 * Virtualized timeline list projecting chat messages, deliverables, and tool call summaries.
 *
 * Purpose: Smoothly render 1,000+ conversation items using @tanstack/react-virtual with stick-to-bottom auto-scroll.
 * Constraints: Zero `any`, DOMPurify-safe MessageItem rendering, < 230 LOC.
 */

"use client";

import type { AttachmentRef, FileRef } from "@agent/contracts";
import { observeElementRect, useVirtualizer, type Rect, type Virtualizer } from "@tanstack/react-virtual";
import { clsx } from "clsx";
import { AlertTriangle, ArrowDown, CheckCircle2, Loader2, MessageSquare, Wrench } from "lucide-react";
import { useMemo, type CSSProperties } from "react";

import { MessageItem } from "@/components/chat/MessageItem";
import { useAutoScroll } from "@/hooks/use-auto-scroll";
import type { Locale } from "@/i18n/config";
import type { TimelineMessage, ToolCallEntry } from "@/lib/event-reducer";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

const ESTIMATED_ROW_HEIGHT_PX = 96;
const EMPTY_ATTACHMENTS: readonly AttachmentRef[] = [];

export type ChatTimelineEntry =
  | { readonly kind: "message"; readonly key: string; readonly ts: string; readonly contentLength: number; readonly message: TimelineMessage; readonly deliverables: readonly FileRef[] }
  | { readonly kind: "tool"; readonly key: string; readonly ts: string; readonly contentLength: number; readonly call: ToolCallEntry };

export interface MessageListProps {
  readonly messages?: readonly TimelineMessage[];
  readonly toolCalls?: readonly ToolCallEntry[];
  readonly deliverables?: readonly FileRef[];
  readonly attachmentsByMessageId?: Readonly<Record<string, readonly AttachmentRef[]>>;
  readonly autoScroll?: boolean;
  readonly overscan?: number;
  readonly onDownloadFile?: (file: FileRef) => Promise<void> | void;
  readonly onSelectToolCall?: (call: ToolCallEntry) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Combine messages and tool calls into a stable chronological list for virtualization. */
export function buildChatTimelineEntries(
  messages: readonly TimelineMessage[],
  toolCalls: readonly ToolCallEntry[] = [],
  deliverables: readonly FileRef[] = [],
): readonly ChatTimelineEntry[] {
  let lastFinalAssistantIdx = -1;
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const msg = messages[i];
    if (msg && msg.role === "assistant" && !msg.streaming) { lastFinalAssistantIdx = i; break; }
  }
  const msgEntries: ChatTimelineEntry[] = messages.map((message, index) => ({
    kind: "message",
    key: `msg-${message.id}-${message.seq}`,
    ts: message.ts,
    contentLength: message.content.length,
    message,
    deliverables: index === lastFinalAssistantIdx ? deliverables : [],
  }));
  if (toolCalls.length === 0) return msgEntries;
  const toolEntries: ChatTimelineEntry[] = toolCalls.map((call) => ({
    kind: "tool", key: `tool-${call.stepId}`, ts: call.startedAt, contentLength: call.outputPreview.length, call,
  }));
  return [...msgEntries, ...toolEntries].sort((a, b) => a.ts.localeCompare(b.ts));
}

function observeViewportRect(instance: Virtualizer<HTMLDivElement, HTMLDivElement>, cb: (rect: Rect) => void): (() => void) | undefined {
  return observeElementRect(instance, (rect) => cb(rect.height > 0 ? rect : { width: rect.width || 640, height: 600 }));
}

function ToolSummaryRow({ call, onSelect, locale }: { readonly call: ToolCallEntry; readonly onSelect?: (call: ToolCallEntry) => void; readonly locale: Locale }) {
  const preview = call.error?.message ?? call.outputPreview;
  return (
    <div className="px-1 py-1">
      <button
        type="button"
        onClick={() => onSelect?.(call)}
        className="flex w-full items-center gap-2 rounded-lg border border-border bg-surface-elevated/70 px-3 py-1.5 text-left text-xs text-text-muted transition-colors hover:bg-surface-elevated hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
      >
        <Wrench className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
        <span className="font-mono font-medium text-text">{call.tool}</span>
        {call.status === "running" ? (
          <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-info" aria-hidden="true" />
        ) : call.status === "ok" ? (
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />
        ) : (
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-danger" aria-hidden="true" />
        )}
        <span className="min-w-0 flex-1 truncate">{call.status === "running" ? t("chat.runningTool", locale, { tool: call.tool }) : preview}</span>
      </button>
    </div>
  );
}

/** Virtualized scrollable message and tool-summary timeline with stick-to-bottom control. */
export function MessageList({
  messages: messagesProp, toolCalls: toolCallsProp, deliverables: deliverablesProp, attachmentsByMessageId,
  autoScroll = true, overscan = 5, onDownloadFile, onSelectToolCall, locale: localeProp, className,
}: MessageListProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeMessages = useTaskStore((s) => s.execution.messages);
  const storeToolCalls = useTaskStore((s) => s.execution.toolCalls);
  const storeDeliverables = useTaskStore((s) => s.execution.deliverables);

  const locale = localeProp ?? storeLocale;
  const messages = messagesProp ?? storeMessages;
  const toolCalls = toolCallsProp ?? (messagesProp === undefined ? storeToolCalls : []);
  const deliverables = deliverablesProp ?? (messagesProp === undefined ? storeDeliverables : []);
  const entries = useMemo(() => buildChatTimelineEntries(messages, toolCalls, deliverables), [messages, toolCalls, deliverables]);

  const lastEntry = entries[entries.length - 1];
  const { containerRef, isAtBottom, hasNewContent, onScroll, scrollToBottom } = useAutoScroll<HTMLDivElement>(
    [entries.length, lastEntry?.key ?? "", lastEntry?.contentLength ?? 0],
    { enabled: autoScroll },
  );

  const virtualizer = useVirtualizer<HTMLDivElement, HTMLDivElement>({
    count: entries.length,
    getScrollElement: () => containerRef.current,
    estimateSize: () => ESTIMATED_ROW_HEIGHT_PX,
    overscan,
    initialRect: { width: 640, height: 600 },
    observeElementRect: observeViewportRect,
    getItemKey: (index) => entries[index]?.key ?? index,
    measureElement: (el, _entry, instance) => (el.offsetHeight > 0 ? el.offsetHeight : instance.options.estimateSize(instance.indexFromElement(el))),
  });

  return (
    <div className={clsx("relative flex min-h-0 flex-1 flex-col", className)}>
      <div
        ref={containerRef}
        role="log"
        aria-live="off"
        aria-label={t("chat.title", locale)}
        data-testid="chat-scroll-container"
        onScroll={onScroll}
        className="min-h-0 flex-1 overflow-y-auto px-3 py-3 sm:px-4"
      >
        {entries.length === 0 ? (
          <div className="flex h-full min-h-[12rem] flex-col items-center justify-center gap-2 text-center text-sm text-text-muted">
            <MessageSquare className="h-6 w-6 opacity-60" aria-hidden="true" />
            <p>{t("chat.emptyConversation", locale)}</p>
          </div>
        ) : (
          <div data-testid="virtual-list-inner" style={{ height: `${virtualizer.getTotalSize()}px`, position: "relative", width: "100%" }}>
            {virtualizer.getVirtualItems().map((virtualRow) => {
              const entry = entries[virtualRow.index];
              if (!entry) return null;
              const rowStyle: CSSProperties = { position: "absolute", top: 0, left: 0, width: "100%", transform: `translateY(${virtualRow.start}px)` };
              return (
                <div key={entry.key} ref={virtualizer.measureElement} data-index={virtualRow.index} style={rowStyle}>
                  {entry.kind === "message" ? (
                    <MessageItem
                      message={entry.message}
                      attachments={attachmentsByMessageId?.[entry.message.id] ?? EMPTY_ATTACHMENTS}
                      deliverables={entry.deliverables}
                      onDownloadFile={onDownloadFile}
                      locale={locale}
                    />
                  ) : (
                    <ToolSummaryRow call={entry.call} onSelect={onSelectToolCall} locale={locale} />
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {!isAtBottom && hasNewContent && (
        <button
          type="button"
          onClick={() => scrollToBottom("smooth")}
          className="absolute bottom-3 left-1/2 z-10 inline-flex -translate-x-1/2 items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1.5 text-xs font-medium text-text shadow-popover transition-colors hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <ArrowDown className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>{t("chat.jumpToLatest", locale)}</span>
        </button>
      )}
    </div>
  );
}
