/**
 * Sandboxed iframe preview for agent-generated web outputs.
 * Enforces `sandbox="allow-scripts allow-forms"` without `allow-same-origin`.
 */

"use client";

import { Globe } from "lucide-react";

const ENFORCED_SANDBOX_ATTR = "allow-scripts allow-forms";

export interface PreviewFrameProps {
  readonly title: string;
  readonly src: string;
  readonly port?: number;
}

/** Renders an isolated preview iframe that cannot access the parent origin. */
export function PreviewFrame({ title, src, port }: PreviewFrameProps) {
  return (
    <section
      aria-label={`Preview ${title}`}
      className="flex flex-col overflow-hidden rounded-lg border border-border bg-surface"
    >
      <header className="flex items-center justify-between border-b border-border px-3 py-2">
        <div className="flex items-center gap-2 text-xs font-medium text-text">
          <Globe className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
          <span>{title}</span>
        </div>
        {port !== undefined && (
          <span className="text-xs text-text-muted">Port {port}</span>
        )}
      </header>

      <iframe
        title={title}
        src={src}
        sandbox={ENFORCED_SANDBOX_ATTR}
        referrerPolicy="no-referrer"
        className="h-96 w-full border-0 bg-white"
      />
    </section>
  );
}
