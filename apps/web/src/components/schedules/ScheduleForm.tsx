/**
 * Form for creating or editing a recurring task schedule.
 *
 * Purpose: Collect schedule name, timezone, cron expression (via CronBuilder), and prompt.
 */

"use client";

import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import type { CreateScheduleInput } from "@/hooks/use-schedules";
import type { Locale } from "@/i18n/config";
import { isValidCron } from "@/lib/cron-human";

import { CronBuilder } from "./CronBuilder";

export interface ScheduleFormProps {
  readonly initialValues?: Partial<CreateScheduleInput>;
  readonly onSubmit: (input: CreateScheduleInput) => Promise<void> | void;
  readonly onCancel?: () => void;
  readonly submitLabel?: string;
  readonly locale?: Locale;
}

const TIMEZONES = [
  "Asia/Bangkok",
  "UTC",
  "Asia/Tokyo",
  "Europe/London",
  "America/New_York",
] as const;

/** Validated form for creating or updating a recurring schedule. */
export function ScheduleForm({
  initialValues,
  onSubmit,
  onCancel,
  submitLabel,
  locale = "th",
}: ScheduleFormProps) {
  const isTh = locale === "th";
  const nameId = useId();
  const tzId = useId();
  const promptId = useId();

  const [name, setName] = useState(initialValues?.name ?? "");
  const [timezone, setTimezone] = useState(initialValues?.timezone ?? "Asia/Bangkok");
  const [cron, setCron] = useState(initialValues?.cron ?? "0 9 * * *");
  const [prompt, setPrompt] = useState(initialValues?.prompt ?? "");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmedName = name.trim();
    const trimmedPrompt = prompt.trim();
    const trimmedCron = cron.trim();

    if (!trimmedName) {
      setError(isTh ? "กรุณากรอกชื่อตารางเวลา" : "Schedule name is required.");
      return;
    }
    if (!isValidCron(trimmedCron)) {
      setError(isTh ? "รูปแบบ Cron ไม่ถูกต้อง" : "Invalid cron expression.");
      return;
    }
    if (!trimmedPrompt) {
      setError(isTh ? "กรุณากรอกคำสั่ง Prompt" : "Prompt is required.");
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      await onSubmit({
        name: trimmedName,
        timezone,
        cron: trimmedCron,
        prompt: trimmedPrompt,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : isTh ? "บันทึกไม่สำเร็จ" : "Failed to save.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-1.5">
        <label htmlFor={nameId} className="block text-sm font-medium text-text">
          {isTh ? "ชื่อตารางเวลา" : "Schedule name"}
        </label>
        <input
          id={nameId}
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder={isTh ? "เช่น สรุปข่าวประจำวัน" : "e.g. Daily news digest"}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={tzId} className="block text-sm font-medium text-text">
          {isTh ? "เขตเวลา" : "Timezone"}
        </label>
        <select
          id={tzId}
          value={timezone}
          onChange={(e) => setTimezone(e.target.value)}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        >
          {TIMEZONES.map((tz) => (
            <option key={tz} value={tz}>
              {tz}
            </option>
          ))}
        </select>
      </div>

      <CronBuilder value={cron} onChange={setCron} timezone={timezone} locale={locale} />

      <div className="space-y-1.5">
        <label htmlFor={promptId} className="block text-sm font-medium text-text">
          {isTh ? "คำสั่ง Prompt" : "Task prompt"}
        </label>
        <textarea
          id={promptId}
          rows={4}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder={isTh ? "ระบุสิ่งที่ต้องการให้ AI ทำ..." : "Describe what the agent should run..."}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}

      <div className="flex justify-end gap-2">
        {onCancel && (
          <Button variant="outline" onClick={onCancel} disabled={submitting}>
            {isTh ? "ยกเลิก" : "Cancel"}
          </Button>
        )}
        <Button type="submit" loading={submitting}>
          {submitLabel ?? (isTh ? "บันทึกตารางเวลา" : "Save schedule")}
        </Button>
      </div>
    </form>
  );
}
