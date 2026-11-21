/**
 * Table displaying recent schedule or webhook trigger run history.
 *
 * Purpose: Show triggered timestamp, dispatch status, and linked task ID.
 */

"use client";

import Link from "next/link";

import type { ScheduleTrigger } from "@/hooks/use-schedules";
import type { Locale } from "@/i18n/config";

export interface RunHistoryTableProps {
  readonly triggers: readonly ScheduleTrigger[];
  readonly isLoading?: boolean;
  readonly locale?: Locale;
}

/** Renders a table of schedule trigger executions and their status. */
export function RunHistoryTable({
  triggers,
  isLoading = false,
  locale = "th",
}: RunHistoryTableProps) {
  const isTh = locale === "th";

  if (isLoading) {
    return (
      <div className="h-32 animate-pulse rounded-lg border border-border bg-surface-elevated" />
    );
  }

  if (triggers.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-surface p-6 text-center text-sm text-text-muted">
        {isTh ? "ยังไม่มีประวัติการทำงาน" : "No run history yet."}
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-surface-elevated text-xs text-text-muted">
          <tr>
            <th className="px-4 py-2.5 font-medium">{isTh ? "เวลาที่ทำงาน" : "Triggered at"}</th>
            <th className="px-4 py-2.5 font-medium">{isTh ? "สถานะ" : "Status"}</th>
            <th className="px-4 py-2.5 font-medium">{isTh ? "งาน" : "Task"}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {triggers.map((trig) => (
            <tr key={trig.id}>
              <td className="px-4 py-2.5 text-text">
                {new Date(trig.triggered_at).toLocaleString(isTh ? "th-TH" : "en-US")}
              </td>
              <td className="px-4 py-2.5">
                <span className="rounded-full bg-surface-elevated px-2 py-0.5 text-xs font-medium text-text">
                  {trig.status}
                </span>
              </td>
              <td className="px-4 py-2.5 text-text-muted">
                {trig.task_id ? (
                  <Link href={`/tasks/${trig.task_id}`} className="text-primary hover:underline">
                    {trig.task_id}
                  </Link>
                ) : (
                  "—"
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
