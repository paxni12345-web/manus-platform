"use client";

import React from "react";

export interface MarketplaceReviewItem {
  readonly id: string;
  readonly authorId: string;
  readonly rating: number;
  readonly comment: string;
  readonly verifiedInstall: boolean;
  readonly createdAt: string;
}

export interface ReviewListProps {
  readonly reviews: readonly MarketplaceReviewItem[];
  readonly onReportAbuse?: (reviewId: string) => void;
}

/** Displays verified installer reviews with abuse reporting action. */
export function ReviewList({ reviews, onReportAbuse }: ReviewListProps) {
  if (reviews.length === 0) {
    return (
      <p className="rounded border border-border bg-surface p-4 text-sm text-text-muted">
        No reviews yet.
      </p>
    );
  }

  return (
    <ul className="space-y-3">
      {reviews.map((rev) => (
        <li
          key={rev.id}
          className="rounded-lg border border-border bg-surface p-3 text-sm"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-text">{"★".repeat(rev.rating)}</span>
              {rev.verifiedInstall && (
                <span className="rounded bg-bg px-1.5 py-0.5 text-[11px] font-medium text-accent">
                  Verified Install
                </span>
              )}
            </div>
            {onReportAbuse && (
              <button
                type="button"
                onClick={() => onReportAbuse(rev.id)}
                className="text-xs text-text-muted hover:underline"
              >
                Report abuse
              </button>
            )}
          </div>
          <p className="mt-1.5 text-sm text-text">{rev.comment}</p>
          <p className="mt-1 text-xs text-text-muted">
            {rev.authorId} · {rev.createdAt}
          </p>
        </li>
      ))}
    </ul>
  );
}
