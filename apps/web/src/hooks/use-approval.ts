/**
 * Hook for submitting ask_user answers and high-risk approval decisions to the task messages API.
 *
 * Purpose: Centralize AskUserCard, ApprovalCard, and TakeoverBanner POST /v1/tasks/{id}/messages calls.
 * Constraints: Zero `any`, localized error normalization, never fabricates fake SSE seq numbers, < 130 LOC.
 */

"use client";

import type { ApprovalId } from "@agent/contracts";
import { useCallback, useState } from "react";

import type { Locale } from "@/i18n/config";
import { apiClient, type ApiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface UseApprovalOptions {
  readonly taskId?: string | null;
  readonly locale?: Locale;
  readonly client?: Pick<ApiClient, "postTaskMessage">;
}

export interface UseApprovalResult {
  readonly submitting: boolean;
  readonly error: string | null;
  readonly lastSubmittedAnswer: string | null;
  readonly resolvedApprovals: Readonly<Record<string, boolean>>;
  readonly submitAnswer: (answer: string) => Promise<boolean>;
  readonly submitApproval: (approvalId: ApprovalId, approved: boolean) => Promise<boolean>;
  readonly clearError: () => void;
}

/** Submit user responses for ask_user prompts, browser takeover, and approval gates. */
export function useApproval(options: UseApprovalOptions = {}): UseApprovalResult {
  const storeLocale = useUiStore((s) => s.locale);
  const storeTaskId = useTaskStore((s) => s.activeTask?.id ?? s.execution.taskId);

  const locale = options.locale ?? storeLocale;
  const resolvedTaskId = options.taskId !== undefined ? options.taskId : storeTaskId;
  const client = options.client ?? apiClient;

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastSubmittedAnswer, setLastSubmittedAnswer] = useState<string | null>(null);
  const [resolvedApprovals, setResolvedApprovals] = useState<Readonly<Record<string, boolean>>>({});

  const submitAnswer = useCallback(
    async (answer: string): Promise<boolean> => {
      const trimmed = answer.trim();
      if (!trimmed || !resolvedTaskId || submitting) return false;
      setSubmitting(true);
      setError(null);
      try {
        await client.postTaskMessage(resolvedTaskId, { content: trimmed });
        setLastSubmittedAnswer(trimmed);
        return true;
      } catch (err) {
        const message = err instanceof Error && err.message ? err.message : t("common.unknownError", locale);
        setError(message);
        return false;
      } finally {
        setSubmitting(false);
      }
    },
    [client, locale, resolvedTaskId, submitting],
  );

  const submitApproval = useCallback(
    async (approvalId: ApprovalId, approved: boolean): Promise<boolean> => {
      if (!approvalId || !resolvedTaskId || submitting) return false;
      setSubmitting(true);
      setError(null);
      try {
        await client.postTaskMessage(resolvedTaskId, { approval_id: approvalId, approved });
        setResolvedApprovals((prev) => ({ ...prev, [approvalId]: approved }));
        return true;
      } catch (err) {
        const message = err instanceof Error && err.message ? err.message : t("common.unknownError", locale);
        setError(message);
        return false;
      } finally {
        setSubmitting(false);
      }
    },
    [client, locale, resolvedTaskId, submitting],
  );

  const clearError = useCallback(() => setError(null), []);

  return {
    submitting,
    error,
    lastSubmittedAnswer,
    resolvedApprovals,
    submitAnswer,
    submitApproval,
    clearError,
  };
}
