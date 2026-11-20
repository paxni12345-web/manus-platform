/**
 * Read-only public task replay view accessed via share link (`/share/[token]`).
 *
 * Purpose: Fetch shared replay timeline without auth and render scrubbed messages, plan, and deliverables safely.
 * Constraints: Zero `any`, DOMPurify-sanitized Markdown, read-only (no mutations), < 220 LOC.
 */

"use client";

import { useQuery } from "@tanstack/react-query";
import { FileText, Pause, Play, RotateCcw } from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { TaskStatusBadge } from "@/components/chat/TaskStatusBadge";
import { PlanPanel } from "@/components/plan/PlanPanel";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import { apiClient } from "@/lib/api-client";
import { createInitialTaskExecutionState, sliceReplayState } from "@/lib/event-reducer";
import { formatBytes, formatDateTime, formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { renderMarkdown } from "@/lib/markdown";
import { useUiStore } from "@/stores/ui-store";

/** Public read-only shared task replay route page. */
export default function SharedTaskReplayPage() {
  const params = useParams<{ token: string }>();
  const token = typeof params?.token === "string" ? params.token : "";
  const locale = useUiStore((state) => state.locale);

  const query = useQuery({
    queryKey: ["shared-task", token],
    queryFn: () => apiClient.getSharedTask(token),
    enabled: Boolean(token),
    retry: false,
  });

  const events = useMemo(
    () => [...(query.data?.events ?? [])].sort((a, b) => a.seq - b.seq),
    [query.data?.events],
  );

  const [cursorIndex, setCursorIndex] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (events.length > 0) {
      setCursorIndex(events.length - 1);
    }
  }, [events.length]);

  useEffect(() => {
    if (!playing || events.length === 0) return;
    if (cursorIndex >= events.length - 1) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => {
      setCursorIndex((idx) => Math.min(events.length - 1, idx + 1));
    }, 600);
    return () => clearTimeout(timer);
  }, [playing, cursorIndex, events.length]);

  const replayState = useMemo(() => {
    if (!query.data) return createInitialTaskExecutionState();
    const targetSeq = events[cursorIndex]?.seq ?? 0;
    const base = createInitialTaskExecutionState(query.data.task.id, query.data.task.status);
    return events.length > 0 ? sliceReplayState(events, targetSeq, base) : base;
  }, [query.data, events, cursorIndex]);

  if (query.isLoading) {
    return (
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-8">
        <Skeleton variant="text" width="45%" />
        <Skeleton variant="rect" height={240} />
      </div>
    );
  }

  if (query.isError || !query.data) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <h1 className="text-xl font-semibold text-text">{t("task.errors.notFound", locale)}</h1>
        <p className="mt-2 text-sm text-text-muted">
          {query.error instanceof Error ? query.error.message : t("task.errors.loadFailed", locale)}
        </p>
      </div>
    );
  }

  const { task, deliverables } = query.data;
  const maxIdx = Math.max(0, events.length - 1);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-4">
        <div className="min-w-0 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-info/40 bg-info/10 px-2 py-0.5 text-xs font-medium text-info">
              {t("computer.timeline.replayMode", locale)}
            </span>
            <TaskStatusBadge status={replayState.status} locale={locale} size="sm" />
            <span className="font-mono text-xs text-text-muted">
              {formatMoney(task.spent_usd, locale)}
            </span>
          </div>
          <h1 className="truncate text-xl font-semibold text-text">{task.title}</h1>
          <p className="text-xs text-text-muted">{formatDateTime(task.created_at, locale)}</p>
        </div>

        {events.length > 0 && (
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                if (!playing && cursorIndex >= maxIdx) setCursorIndex(0);
                setPlaying((prev) => !prev);
              }}
              leftIcon={
                playing ? (
                  <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Play className="h-3.5 w-3.5" aria-hidden="true" />
                )
              }
            >
              {playing ? t("computer.timeline.pause", locale) : t("computer.timeline.play", locale)}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              aria-label={t("task.actions.replay", locale)}
              onClick={() => {
                setPlaying(false);
                setCursorIndex(0);
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        )}
      </header>

      {events.length > 0 && (
        <div className="flex items-center gap-3 rounded-lg border border-border bg-surface px-4 py-2.5">
          <input
            type="range"
            min={0}
            max={maxIdx}
            value={cursorIndex}
            aria-label={t("computer.timeline.replayMode", locale)}
            onChange={(e) => {
              setPlaying(false);
              setCursorIndex(Number(e.target.value));
            }}
            className="flex-1 accent-primary"
          />
          <span className="shrink-0 font-mono text-xs text-text-muted">
            {t("computer.timeline.stepOf", locale, { current: cursorIndex + 1, total: events.length })}
          </span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <section
          aria-label={t("chat.title", locale)}
          className="space-y-3 rounded-xl border border-border bg-surface p-4 lg:col-span-2"
        >
          {replayState.messages.length === 0 ? (
            <p className="py-8 text-center text-sm text-text-muted">
              {t("chat.emptyConversation", locale)}
            </p>
          ) : (
            replayState.messages.map((msg) => (
              <article
                key={`${msg.id}-${msg.seq}`}
                className="rounded-lg border border-border/80 bg-surface-elevated/40 p-3"
              >
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-text-muted">
                  {msg.role}
                </p>
                {msg.role === "user" ? (
                  <p className="whitespace-pre-wrap text-sm text-text">{msg.content}</p>
                ) : (
                  <div
                    className="prose-agent text-sm text-text"
                    dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.content) }}
                  />
                )}
              </article>
            ))
          )}
        </section>

        <aside className="space-y-4">
          <PlanPanel plan={replayState.plan} locale={locale} />

          <section
            aria-label={t("chat.deliverables.title", locale)}
            className="space-y-2 rounded-lg border border-border bg-surface p-3.5"
          >
            <h2 className="text-sm font-semibold text-text">
              {t("chat.deliverables.title", locale)}
            </h2>
            {deliverables.length === 0 ? (
              <p className="text-xs text-text-muted">{t("computer.files.empty", locale)}</p>
            ) : (
              <ul className="space-y-1.5">
                {deliverables.map((file) => (
                  <li
                    key={file.id}
                    className="flex items-center justify-between gap-2 rounded-md border border-border px-2.5 py-1.5 text-xs"
                  >
                    <span className="flex min-w-0 items-center gap-1.5">
                      <FileText className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
                      <span className="truncate font-mono text-text">{file.path}</span>
                    </span>
                    <span className="shrink-0 font-mono text-text-muted">
                      {formatBytes(file.size, locale)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
