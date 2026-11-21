/**
 * Visual cron expression builder with presets, human-readable preview, and next-5 runs.
 *
 * Purpose: Let users pick or edit a 5-field cron expression with live validation via @/lib/cron-human.
 */

"use client";

import { useId, useMemo } from "react";

import { Button } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";
import { formatCronHuman, getNextCronRuns, isValidCron } from "@/lib/cron-human";

export interface CronBuilderProps {
  readonly value: string;
  readonly onChange: (cron: string) => void;
  readonly timezone?: string;
  readonly locale?: Locale;
}

const PRESETS: readonly { readonly cron: string; readonly th: string; readonly en: string }[] = [
  { cron: "*/15 * * * *", th: "ทุก 15 นาที", en: "Every 15 min" },
  { cron: "0 9 * * *", th: "ทุกวัน 09:00", en: "Daily 09:00" },
  { cron: "0 9 * * 1", th: "ทุกจันทร์ 09:00", en: "Mon 09:00" },
  { cron: "0 9 1 * *", th: "วันที่ 1 เวลา 09:00", en: "Monthly 1st" },
];

/** Cron expression editor with presets, validation, human summary, and upcoming run times. */
export function CronBuilder({
  value,
  onChange,
  timezone = "Asia/Bangkok",
  locale = "th",
}: CronBuilderProps) {
  const isTh = locale === "th";
  const inputId = useId();
  const valid = isValidCron(value);
  const human = useMemo(() => formatCronHuman(value, locale), [value, locale]);
  const nextRuns = useMemo(
    () => (valid ? getNextCronRuns(value, 5, timezone) : []),
    [value, valid, timezone],
  );

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface-elevated/40 p-4">
      <div className="flex flex-wrap gap-1.5">
        {PRESETS.map((preset) => (
          <Button
            key={preset.cron}
            variant={value.trim() === preset.cron ? "primary" : "outline"}
            size="sm"
            onClick={() => onChange(preset.cron)}
          >
            {isTh ? preset.th : preset.en}
          </Button>
        ))}
      </div>

      <div className="space-y-1">
        <label htmlFor={inputId} className="block text-xs font-medium text-text-muted">
          {isTh ? "นิพจน์ Cron (5 ช่อง)" : "Cron expression (5 fields)"}
        </label>
        <input
          id={inputId}
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder="0 9 * * *"
          className="w-full rounded-md border border-border bg-surface px-3 py-2 font-mono text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      <p
        data-testid="cron-human-summary"
        role={valid ? undefined : "alert"}
        className={`text-xs font-medium ${valid ? "text-text" : "text-danger"}`}
      >
        {human}
      </p>

      {valid && nextRuns.length > 0 && (
        <div className="space-y-1">
          <p className="text-xs font-medium text-text-muted">
            {isTh ? "5 รอบถัดไป:" : "Next 5 runs:"}
          </p>
          <ul className="space-y-0.5 text-xs text-text-muted">
            {nextRuns.map((run) => (
              <li key={run.toISOString()}>
                {run.toLocaleString(isTh ? "th-TH" : "en-US", {
                  timeZone: timezone,
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
