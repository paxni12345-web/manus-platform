/**
 * Runnable example: format and replay task event streams chronologically.
 */

export interface TaskEvent {
  readonly seq: number;
  readonly timestamp: string;
  readonly type: "task.started" | "tool.called" | "approval.requested" | "task.done";
  readonly detail: string;
}

export function formatReplayTimeline(events: readonly TaskEvent[]): string[] {
  return [...events]
    .sort((a, b) => a.seq - b.seq)
    .map((ev) => `#${ev.seq} [${ev.timestamp}] ${ev.type}: ${ev.detail}`);
}

const sampleEvents: TaskEvent[] = [
  { seq: 2, timestamp: "2026-11-23T10:00:02Z", type: "tool.called", detail: "stripe.list_invoices (ro)" },
  { seq: 1, timestamp: "2026-11-23T10:00:00Z", type: "task.started", detail: "mode=fast" },
  { seq: 3, timestamp: "2026-11-23T10:00:05Z", type: "task.done", detail: "3 overdue invoices summarized" },
];

for (const line of formatReplayTimeline(sampleEvents)) {
  console.log(line);
}
