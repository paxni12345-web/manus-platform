/**
 * Message feedback bar allowing thumbs-up/down rating and optional comment submission.
 *
 * Purpose: Collect user satisfaction feedback on assistant responses and show a thanks state.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { CheckCircle2, ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export type FeedbackRating = "up" | "down";

export interface FeedbackSubmission {
  readonly rating: FeedbackRating;
  readonly comment?: string;
}

export interface FeedbackBarProps {
  readonly messageId?: string;
  readonly onSubmit?: (submission: FeedbackSubmission) => void | Promise<void>;
  readonly thanksMessage?: string;
  readonly className?: string;
}

/** Rating bar with thumbs up/down, optional comment, and post-submit thanks state. */
export function FeedbackBar({
  messageId,
  onSubmit,
  thanksMessage = "Thanks for your feedback!",
  className,
}: FeedbackBarProps) {
  const [rating, setRating] = useState<FeedbackRating | null>(null);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const handleSubmit = async (): Promise<void> => {
    if (!rating || submitting) return;
    setSubmitting(true);
    try {
      const trimmed = comment.trim();
      await onSubmit?.({
        rating,
        ...(trimmed ? { comment: trimmed } : {}),
      });
      setSubmitted(true);
    } finally {
      setSubmitting(false);
    }
  };

  if (submitted) {
    return (
      <div
        role="status"
        data-message-id={messageId}
        className={twMerge(
          clsx(
            "inline-flex items-center gap-1.5 rounded-lg border border-success/30 bg-success/10 px-3 py-1.5 text-xs font-medium text-success",
            className,
          ),
        )}
      >
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{thanksMessage}</span>
      </div>
    );
  }

  return (
    <div
      data-message-id={messageId}
      className={twMerge(clsx("flex flex-col gap-2", className))}
    >
      <div className="flex items-center gap-1.5">
        <span className="text-xs text-text-muted">Helpful?</span>
        <Button
          variant={rating === "up" ? "primary" : "ghost"}
          size="sm"
          aria-label="Thumbs up"
          aria-pressed={rating === "up"}
          onClick={() => setRating("up")}
        >
          <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
        <Button
          variant={rating === "down" ? "danger" : "ghost"}
          size="sm"
          aria-label="Thumbs down"
          aria-pressed={rating === "down"}
          onClick={() => setRating("down")}
        >
          <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>

      {rating !== null && (
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Optional comment..."
            aria-label="Feedback comment"
            className="min-w-[12rem] flex-1 rounded-md border border-border bg-bg px-2.5 py-1.5 text-xs text-text placeholder:text-text-muted focus:border-primary focus:outline-none"
          />
          <Button
            variant="primary"
            size="sm"
            loading={submitting}
            onClick={() => void handleSubmit()}
          >
            Submit
          </Button>
        </div>
      )}
    </div>
  );
}
