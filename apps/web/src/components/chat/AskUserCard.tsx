/**
 * Interactive AskUserCard presenting agent question options and optional free-text reply.
 *
 * Purpose: Unblock waiting_user tasks by letting users pick a suggested choice or type a custom response.
 * Constraints: Zero `any`, dismisses cleanly once answered, Thai/English i18n, < 160 LOC.
 */

"use client";

import type { AskUserPayload } from "@agent/contracts";
import { clsx } from "clsx";
import { MessageCircleQuestion, Send } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { useApproval } from "@/hooks/use-approval";
import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface AskUserCardProps {
  readonly askUser?: AskUserPayload | null;
  readonly taskId?: string | null;
  readonly onSubmitAnswer?: (answer: string) => Promise<void> | void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Interactive card for answering agent ask_user questions with choices and/or free text. */
export function AskUserCard({
  askUser: askUserProp,
  taskId,
  onSubmitAnswer,
  locale: localeProp,
  className,
}: AskUserCardProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeAskUser = useTaskStore((s) => s.execution.pendingAskUser);
  const locale = localeProp ?? storeLocale;
  const askUser = askUserProp !== undefined ? askUserProp : storeAskUser;

  const [freeText, setFreeText] = useState("");
  const [answeredKey, setAnsweredKey] = useState<string | null>(null);
  const [localSubmitting, setLocalSubmitting] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const approvalHook = useApproval({ taskId, locale });

  if (!askUser) return null;
  const questionKey = `${askUser.question}::${askUser.options.join("|")}`;
  if (answeredKey === questionKey) return null;

  const busy = localSubmitting || approvalHook.submitting;
  const activeError = localError ?? approvalHook.error;
  const showFreeText = askUser.allow_free_text || askUser.options.length === 0;

  const submitAnswer = async (answer: string): Promise<void> => {
    const trimmed = answer.trim();
    if (!trimmed || busy) return;
    setLocalError(null);

    if (onSubmitAnswer) {
      setLocalSubmitting(true);
      try {
        await onSubmitAnswer(trimmed);
        setFreeText("");
        setAnsweredKey(questionKey);
      } catch (err) {
        setLocalError(err instanceof Error && err.message ? err.message : t("common.unknownError", locale));
      } finally {
        setLocalSubmitting(false);
      }
      return;
    }

    const ok = await approvalHook.submitAnswer(trimmed);
    if (ok) {
      setFreeText("");
      setAnsweredKey(questionKey);
    }
  };

  const handleFormSubmit = (event: FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    void submitAnswer(freeText);
  };

  return (
    <section
      aria-label={t("chat.askUser.title", locale)}
      className={clsx("rounded-xl border border-warning/40 bg-warning/5 p-3.5 shadow-sm", className)}
    >
      <div className="flex items-start gap-2.5">
        <MessageCircleQuestion className="mt-0.5 h-4 w-4 shrink-0 text-warning" aria-hidden="true" />
        <div className="min-w-0 flex-1 space-y-2.5">
          <div>
            <p className="text-xs font-semibold text-warning">{t("chat.askUser.title", locale)}</p>
            <p className="mt-0.5 text-sm font-medium text-text">{askUser.question}</p>
          </div>

          {askUser.options.length > 0 && (
            <div className="flex flex-wrap gap-2" role="group" aria-label={askUser.question}>
              {askUser.options.map((option) => (
                <Button
                  key={option}
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={busy}
                  onClick={() => void submitAnswer(option)}
                >
                  {option}
                </Button>
              ))}
            </div>
          )}

          {showFreeText && (
            <form onSubmit={handleFormSubmit} className="flex items-center gap-2">
              <input
                type="text"
                value={freeText}
                disabled={busy}
                onChange={(e) => setFreeText(e.target.value)}
                placeholder={t("chat.askUser.placeholder", locale)}
                aria-label={t("chat.askUser.placeholder", locale)}
                className="h-8 min-w-0 flex-1 rounded-md border border-border bg-surface px-2.5 text-sm text-text placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-50"
              />
              <Button
                type="submit"
                variant="primary"
                size="sm"
                loading={busy}
                disabled={!freeText.trim() || busy}
                rightIcon={<Send className="h-3.5 w-3.5" aria-hidden="true" />}
              >
                {t("chat.askUser.submit", locale)}
              </Button>
            </form>
          )}

          {activeError && (
            <p role="alert" className="text-xs text-danger">
              {activeError}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
