/**
 * Accessible live captions display for Thai and English realtime speech.
 */

"use client";

export interface CaptionEntry {
  readonly id: string;
  readonly speaker: "user" | "agent";
  readonly text: string;
  readonly lang?: string;
}

export interface LiveCaptionsProps {
  readonly captions: readonly CaptionEntry[];
}

/** Screen-reader-accessible ARIA live region for realtime speech captions. */
export function LiveCaptions({ captions }: LiveCaptionsProps) {
  return (
    <section
      aria-label="Live captions"
      aria-live="polite"
      aria-atomic="false"
      role="status"
      className="flex max-h-48 flex-col gap-2 overflow-y-auto rounded-lg border border-border bg-surface p-3 text-sm"
    >
      {captions.length === 0 ? (
        <p className="text-xs text-text-muted">Listening for speech…</p>
      ) : (
        captions.map((item) => (
          <p key={item.id} lang={item.lang ?? "th"} className="leading-relaxed">
            <span className="mr-2 font-semibold capitalize text-text">
              {item.speaker}:
            </span>
            <span className="text-text-muted">{item.text}</span>
          </p>
        ))
      )}
    </section>
  );
}
