/**
 * Chronological timeline of typed messages exchanged between team agents.
 */

"use client";

import { ArrowRight, MessageSquare } from "lucide-react";

export type TeamMessageKind = "request" | "result" | "question" | "critique";

export interface TeamMessageItem {
  readonly messageId: string;
  readonly senderId: string;
  readonly recipientId: string;
  readonly kind: TeamMessageKind;
  readonly content: string;
  readonly artifactRef?: string | null;
  readonly createdAt: string;
}

export interface MessageTimelineProps {
  readonly messages: readonly TeamMessageItem[];
}

const KIND_STYLE: Record<TeamMessageKind, string> = {
  request: "bg-blue-500/10 text-blue-500",
  result: "bg-emerald-500/10 text-emerald-500",
  question: "bg-amber-500/10 text-amber-500",
  critique: "bg-purple-500/10 text-purple-500",
};

/** Displays ordered inter-agent messages with kind badges and artifact refs. */
export function MessageTimeline({ messages }: MessageTimelineProps) {
  return (
    <section
      aria-label="Agent message timeline"
      className="rounded-lg border border-border bg-surface p-4"
    >
      <div className="mb-3 flex items-center gap-2">
        <MessageSquare className="h-4 w-4 text-text-muted" aria-hidden="true" />
        <h2 className="text-sm font-semibold text-text">Message Timeline</h2>
      </div>

      {messages.length === 0 ? (
        <p className="text-xs text-text-muted">No inter-agent messages yet.</p>
      ) : (
        <ol className="space-y-3">
          {messages.map((msg) => (
            <li
              key={msg.messageId}
              className="rounded-md border border-border bg-surface-muted p-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="flex items-center gap-1.5 font-medium text-text">
                  <span>{msg.senderId}</span>
                  <ArrowRight className="h-3 w-3 text-text-muted" aria-hidden="true" />
                  <span>{msg.recipientId}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span
                    className={`rounded-full px-2 py-0.5 font-medium ${KIND_STYLE[msg.kind]}`}
                  >
                    {msg.kind}
                  </span>
                  <time className="text-text-muted">{msg.createdAt}</time>
                </span>
              </div>
              <p className="mt-1.5 text-xs text-text">{msg.content}</p>
              {msg.artifactRef && (
                <p className="mt-1 font-mono text-[11px] text-text-muted">
                  Artifact: {msg.artifactRef}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
