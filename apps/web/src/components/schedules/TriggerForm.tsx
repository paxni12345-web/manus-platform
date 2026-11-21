/**
 * Webhook trigger creation form with one-time URL and secret reveal.
 *
 * Purpose: Create a webhook trigger and display its URL + secret exactly once until dismissed.
 */

"use client";

import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";

import { WebhookUrlCopy } from "./WebhookUrlCopy";

export interface CreatedWebhookTrigger {
  readonly webhook_url: string;
  readonly secret: string;
}

export interface CreateWebhookTriggerInput {
  readonly name: string;
  readonly prompt_template: string;
}

export interface TriggerFormProps {
  readonly onCreateTrigger: (input: CreateWebhookTriggerInput) => Promise<CreatedWebhookTrigger>;
  readonly locale?: Locale;
}

/** Form for creating a webhook trigger and revealing its URL and secret once. */
export function TriggerForm({ onCreateTrigger, locale = "th" }: TriggerFormProps) {
  const isTh = locale === "th";
  const nameId = useId();
  const promptId = useId();

  const [name, setName] = useState("");
  const [promptTemplate, setPromptTemplate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [created, setCreated] = useState<CreatedWebhookTrigger | null>(null);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmedName = name.trim();
    const trimmedPrompt = promptTemplate.trim();
    if (!trimmedName || !trimmedPrompt) {
      setError(isTh ? "กรุณากรอกชื่อและคำสั่ง Prompt" : "Name and prompt template are required.");
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const result = await onCreateTrigger({
        name: trimmedName,
        prompt_template: trimmedPrompt,
      });
      setCreated(result);
      setName("");
      setPromptTemplate("");
    } catch (err) {
      setError(err instanceof Error ? err.message : isTh ? "สร้างไม่สำเร็จ" : "Failed to create trigger.");
    } finally {
      setSubmitting(false);
    }
  };

  if (created) {
    return (
      <div className="space-y-4 rounded-xl border border-border bg-surface p-5">
        <p className="text-sm font-medium text-amber-600 dark:text-amber-400">
          {isTh
            ? "บันทึก Webhook URL และ Secret นี้ทันที — Secret จะแสดงเพียงครั้งเดียวเท่านั้น"
            : "Save this Webhook URL and Secret now — the secret is displayed only once."}
        </p>
        <WebhookUrlCopy url={created.webhook_url} secret={created.secret} locale={locale} />
        <Button variant="outline" onClick={() => setCreated(null)}>
          {isTh ? "เสร็จสิ้น" : "Done"}
        </Button>
      </div>
    );
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-xl border border-border bg-surface p-5"
    >
      <div className="space-y-1.5">
        <label htmlFor={nameId} className="block text-sm font-medium text-text">
          {isTh ? "ชื่อ Trigger" : "Trigger name"}
        </label>
        <input
          id={nameId}
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder={isTh ? "เช่น GitHub Release Hook" : "e.g. GitHub Release Hook"}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={promptId} className="block text-sm font-medium text-text">
          {isTh ? "เทมเพลตคำสั่ง Prompt" : "Prompt template"}
        </label>
        <textarea
          id={promptId}
          rows={3}
          value={promptTemplate}
          onChange={(e) => setPromptTemplate(e.target.value)}
          placeholder={isTh ? "สรุปเหตุการณ์: {{payload}}" : "Summarize event: {{payload}}"}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}

      <Button type="submit" loading={submitting}>
        {isTh ? "สร้าง Webhook Trigger" : "Create webhook trigger"}
      </Button>
    </form>
  );
}
