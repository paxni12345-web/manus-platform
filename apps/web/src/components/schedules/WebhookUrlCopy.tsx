/**
 * Copyable webhook URL (and optional one-time secret) display component.
 *
 * Purpose: Let users copy webhook endpoint URLs and secrets to the clipboard with feedback.
 */

"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";

export interface WebhookUrlCopyProps {
  readonly url: string;
  readonly secret?: string;
  readonly label?: string;
  readonly locale?: Locale;
}

/** Displays a webhook URL and optional secret with clipboard copy buttons. */
export function WebhookUrlCopy({
  url,
  secret,
  label,
  locale = "th",
}: WebhookUrlCopyProps) {
  const isTh = locale === "th";
  const [copiedField, setCopiedField] = useState<"url" | "secret" | null>(null);

  const handleCopy = async (value: string, field: "url" | "secret") => {
    await navigator.clipboard.writeText(value);
    setCopiedField(field);
  };

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface-elevated/50 p-4">
      <div className="space-y-1">
        <p className="text-xs font-medium text-text-muted">
          {label ?? (isTh ? "Webhook URL" : "Webhook URL")}
        </p>
        <div className="flex items-center gap-2">
          <code
            data-testid="webhook-url-value"
            className="min-w-0 flex-1 truncate rounded bg-surface px-2.5 py-1.5 font-mono text-xs text-text"
          >
            {url}
          </code>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleCopy(url, "url")}
            leftIcon={copiedField === "url" ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          >
            {copiedField === "url" ? (isTh ? "คัดลอกแล้ว" : "Copied") : isTh ? "คัดลอก URL" : "Copy URL"}
          </Button>
        </div>
      </div>

      {secret && (
        <div className="space-y-1">
          <p className="text-xs font-medium text-text-muted">
            {isTh ? "Webhook Secret (แสดงครั้งเดียว)" : "Webhook Secret (shown once)"}
          </p>
          <div className="flex items-center gap-2">
            <code
              data-testid="webhook-secret-value"
              className="min-w-0 flex-1 truncate rounded bg-surface px-2.5 py-1.5 font-mono text-xs text-text"
            >
              {secret}
            </code>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleCopy(secret, "secret")}
              leftIcon={
                copiedField === "secret" ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />
              }
            >
              {copiedField === "secret"
                ? isTh
                  ? "คัดลอกแล้ว"
                  : "Copied"
                : isTh
                  ? "คัดลอก Secret"
                  : "Copy Secret"}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
