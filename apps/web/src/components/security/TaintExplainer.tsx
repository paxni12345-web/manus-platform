/**
 * Plain-language explanation card showing why an action needs approval based on where data came from.
 *
 * Purpose: Help non-technical users understand data-source risks before approving an action.
 * Constraints: Zero `any`, zero technical jargon in rendered copy, < 150 LOC.
 */

"use client";

export type DataOrigin =
  | "trusted_user"
  | "untrusted_web"
  | "untrusted_file"
  | "untrusted_tool"
  | "memory"
  | "secret"
  | string;

interface OriginSummary {
  readonly label: string;
  readonly detail: string;
}

const ORIGIN_COPY: Readonly<Record<string, OriginSummary>> = {
  untrusted_web: {
    label: "From a website you visited",
    detail: "Web pages can include hidden instructions that try to steer actions.",
  },
  untrusted_file: {
    label: "From a file you opened or uploaded",
    detail: "Documents or spreadsheets may contain text meant to trigger unexpected steps.",
  },
  untrusted_tool: {
    label: "From a connected app or tool",
    detail: "Information returned by an external service has not been verified yet.",
  },
  memory: {
    label: "From saved notes or past chats",
    detail: "This uses details remembered from earlier conversations.",
  },
  secret: {
    label: "Includes private account details",
    detail: "Passwords, keys, or private tokens could be shared if you continue.",
  },
  trusted_user: {
    label: "From your own message",
    detail: "You asked for this directly in the current conversation.",
  },
};

export interface TaintExplainerProps {
  readonly sources: readonly DataOrigin[];
  readonly actionLabel: string;
  readonly reason?: string;
  readonly onApprove?: () => void;
  readonly onDeny?: () => void;
}

/** Plain-language approval card explaining where the data used by an action came from. */
export function TaintExplainer({
  sources,
  actionLabel,
  reason,
  onApprove,
  onDeny,
}: TaintExplainerProps) {
  const uniqueSources = Array.from(new Set(sources));

  return (
    <section
      aria-label="Approval check"
      className="space-y-4 rounded-lg border border-border bg-surface p-5"
    >
      <div className="space-y-1">
        <h3 className="text-base font-semibold text-text">
          Please check before continuing: {actionLabel}
        </h3>
        <p className="text-sm text-text-muted">
          {reason ??
            "This step uses information from outside your direct message, so we want to make sure you intended it."}
        </p>
      </div>

      {uniqueSources.length > 0 && (
        <ul className="space-y-2">
          {uniqueSources.map((src) => {
            const copy = ORIGIN_COPY[src] ?? {
              label: "From an external source",
              detail: "This information came from outside your current message.",
            };
            return (
              <li
                key={src}
                className="rounded-md border border-border bg-bg p-3 text-sm"
              >
                <div className="font-medium text-text">{copy.label}</div>
                <div className="text-xs text-text-muted">{copy.detail}</div>
              </li>
            );
          })}
        </ul>
      )}

      {(onApprove || onDeny) && (
        <div className="flex items-center justify-end gap-2 pt-1">
          {onDeny && (
            <button
              type="button"
              onClick={onDeny}
              className="rounded-md border border-border px-3 py-1.5 text-sm font-medium text-text hover:bg-bg"
            >
              Cancel action
            </button>
          )}
          {onApprove && (
            <button
              type="button"
              onClick={onApprove}
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:opacity-90"
            >
              Allow once
            </button>
          )}
        </div>
      )}
    </section>
  );
}
