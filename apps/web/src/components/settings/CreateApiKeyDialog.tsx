/**
 * Modal dialog to create a new API key and reveal its plaintext secret strictly once.
 *
 * Purpose: Create API keys via ApiClient/onCreate, allow one-time copy, and wipe secret from memory on close.
 * Security invariant: Closing the dialog clears the secret immediately so reopening never exposes it again.
 */

"use client";

import type { CreateApiKeyRequest, CreateApiKeyResponse } from "@agent/contracts";
import { AlertTriangle, Check, Copy, KeyRound } from "lucide-react";
import { useCallback, useEffect, useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

const DEFAULT_SCOPES = ["tasks:read", "tasks:write", "files:read"] as const;

export interface CreateApiKeyDialogProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly onCreate?: (body: CreateApiKeyRequest) => Promise<CreateApiKeyResponse>;
  readonly onCreated?: (result: CreateApiKeyResponse) => void;
  readonly availableScopes?: readonly string[];
  readonly locale?: Locale;
}

/** Accessible API key creation dialog that displays the plaintext secret once and clears it on close. */
export function CreateApiKeyDialog({
  open,
  onOpenChange,
  onCreate,
  onCreated,
  availableScopes = DEFAULT_SCOPES,
  locale: localeProp,
}: CreateApiKeyDialogProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const [name, setName] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<string[]>([...availableScopes]);
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const nameInputId = useId();

  const resetSensitiveState = useCallback(() => {
    setName("");
    setSelectedScopes([...availableScopes]);
    setCreatedSecret(null);
    setCopied(false);
    setSubmitting(false);
    setError(null);
  }, [availableScopes]);

  useEffect(() => {
    if (!open) {
      resetSensitiveState();
    }
  }, [open, resetSensitiveState]);

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) {
      resetSensitiveState();
    }
    onOpenChange(nextOpen);
  };

  const toggleScope = (scope: string) => {
    setSelectedScopes((prev) =>
      prev.includes(scope) ? prev.filter((item) => item !== scope) : [...prev, scope],
    );
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError(t("errors.VALIDATION_ERROR", locale));
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const payload: CreateApiKeyRequest = { name: trimmed, scopes: selectedScopes };
      const res = onCreate ? await onCreate(payload) : await apiClient.createApiKey(payload);
      setCreatedSecret(res.secret);
      onCreated?.(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.unknownError", locale));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopy = async () => {
    if (!createdSecret) return;
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(createdSecret);
    }
    setCopied(true);
  };

  return (
    <Dialog
      open={open}
      onOpenChange={handleOpenChange}
      title={t("settings.apiKeys.create", locale)}
      closeLabel={t("common.close", locale)}
    >
      {createdSecret ? (
        <div className="space-y-4">
          <div
            role="status"
            className="flex items-start gap-2 rounded-md border border-warning/40 bg-warning/10 p-3 text-xs font-medium text-warning"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{t("settings.apiKeys.oneTimeWarning", locale)}</span>
          </div>

          <div className="flex items-center gap-2 rounded-md border border-border bg-surface-elevated p-2.5">
            <code
              data-testid="created-api-key-secret"
              className="min-w-0 flex-1 select-all break-all font-mono text-xs text-text"
            >
              {createdSecret}
            </code>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleCopy()}
              leftIcon={
                copied ? (
                  <Check className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                )
              }
            >
              {copied ? t("common.copied", locale) : t("common.copy", locale)}
            </Button>
          </div>

          <div className="flex justify-end">
            <Button onClick={() => handleOpenChange(false)}>{t("common.close", locale)}</Button>
          </div>
        </div>
      ) : (
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor={nameInputId} className="block text-sm font-medium text-text">
              {t("settings.apiKeys.nameLabel", locale)}
            </label>
            <input
              id={nameInputId}
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t("settings.apiKeys.namePlaceholder", locale)}
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary"
            />
          </div>

          <fieldset className="space-y-2">
            <legend className="text-sm font-medium text-text">
              {t("settings.apiKeys.scopesLabel", locale)}
            </legend>
            <div className="flex flex-wrap gap-2">
              {availableScopes.map((scope) => (
                <label
                  key={scope}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-border bg-surface-elevated px-2.5 py-1 text-xs text-text"
                >
                  <input
                    type="checkbox"
                    checked={selectedScopes.includes(scope)}
                    onChange={() => toggleScope(scope)}
                    className="rounded border-border text-primary focus:ring-primary"
                  />
                  <span className="font-mono">{scope}</span>
                </label>
              ))}
            </div>
          </fieldset>

          {error && (
            <p role="alert" className="text-xs font-medium text-danger">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => handleOpenChange(false)} disabled={submitting}>
              {t("common.cancel", locale)}
            </Button>
            <Button
              type="submit"
              loading={submitting}
              leftIcon={<KeyRound className="h-3.5 w-3.5" aria-hidden="true" />}
            >
              {t("settings.apiKeys.create", locale)}
            </Button>
          </div>
        </form>
      )}
    </Dialog>
  );
}
