/**
 * Audio waveform visualizer for user and agent speech levels.
 */

"use client";

import { useEffect, useState } from "react";

export interface WaveformProps {
  readonly levels: readonly number[];
  readonly speaker: "user" | "agent";
  readonly active?: boolean;
}

/** Renders speech level bars while honoring prefers-reduced-motion. */
export function Waveform({ levels, speaker, active = true }: WaveformProps) {
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const onChange = (event: MediaQueryListEvent) => {
      setReducedMotion(event.matches);
    };
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const bars = levels.length > 0 ? levels : [0.2, 0.4, 0.6, 0.4, 0.2];

  return (
    <div
      role="img"
      aria-label={`${speaker} audio waveform`}
      data-reduced-motion={reducedMotion ? "true" : "false"}
      className="flex h-10 items-center gap-1 rounded-md border border-border bg-surface px-3"
    >
      {bars.map((rawLevel, idx) => {
        const clamped = Math.max(0.1, Math.min(1, rawLevel));
        const heightPct = Math.round(clamped * 100);
        const animateClass =
          active && !reducedMotion ? "transition-all duration-150" : "transition-none";
        return (
          <span
            key={idx}
            style={{ height: `${heightPct}%` }}
            className={`w-1.5 rounded-full ${
              speaker === "agent" ? "bg-emerald-500" : "bg-sky-500"
            } ${animateClass}`}
          />
        );
      })}
    </div>
  );
}
