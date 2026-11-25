/**
 * Interactive video timeline editor for adjusting agent-generated clips.
 */

"use client";

import { ArrowDown, ArrowUp, Film } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface TimelineClip {
  readonly id: string;
  readonly label: string;
  readonly startSec: number;
  readonly durationSec: number;
}

export interface TimelineSpec {
  readonly clips: readonly TimelineClip[];
}

export interface TimelineEditorProps {
  readonly spec: TimelineSpec;
  readonly onChange: (nextSpec: TimelineSpec) => void;
}

/** Allows users to reorder clips and adjust start/duration in a timeline spec. */
export function TimelineEditor({ spec, onChange }: TimelineEditorProps) {
  const updateClip = (
    index: number,
    patch: Partial<Pick<TimelineClip, "startSec" | "durationSec">>,
  ) => {
    const nextClips = spec.clips.map((clip, i) =>
      i === index ? { ...clip, ...patch } : clip,
    );
    onChange({ ...spec, clips: nextClips });
  };

  const moveClip = (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= spec.clips.length) return;
    const nextClips = [...spec.clips];
    const current = nextClips[index];
    const swapped = nextClips[target];
    if (!current || !swapped) return;
    nextClips[index] = swapped;
    nextClips[target] = current;
    onChange({ ...spec, clips: nextClips });
  };

  return (
    <section
      aria-label="Video timeline editor"
      className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4"
    >
      <div className="flex items-center gap-2 text-sm font-semibold text-text">
        <Film className="h-4 w-4 text-text-muted" aria-hidden="true" />
        <span>Timeline Clips ({spec.clips.length})</span>
      </div>

      <ul className="flex flex-col gap-2">
        {spec.clips.map((clip, idx) => (
          <li
            key={clip.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border px-3 py-2"
          >
            <span className="text-sm font-medium text-text">{clip.label}</span>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <label className="flex items-center gap-1 text-text-muted">
                Start(s)
                <input
                  type="number"
                  min={0}
                  value={clip.startSec}
                  aria-label={`${clip.label} start seconds`}
                  onChange={(e) =>
                    updateClip(idx, {
                      startSec: Math.max(0, Number(e.target.value) || 0),
                    })
                  }
                  className="w-16 rounded border border-border bg-surface px-1.5 py-0.5 text-text"
                />
              </label>
              <label className="flex items-center gap-1 text-text-muted">
                Duration(s)
                <input
                  type="number"
                  min={1}
                  value={clip.durationSec}
                  aria-label={`${clip.label} duration seconds`}
                  onChange={(e) =>
                    updateClip(idx, {
                      durationSec: Math.max(1, Number(e.target.value) || 1),
                    })
                  }
                  className="w-16 rounded border border-border bg-surface px-1.5 py-0.5 text-text"
                />
              </label>
              <Button
                size="icon"
                variant="ghost"
                aria-label={`Move ${clip.label} up`}
                onClick={() => moveClip(idx, -1)}
                disabled={idx === 0}
              >
                <ArrowUp className="h-3.5 w-3.5" />
              </Button>
              <Button
                size="icon"
                variant="ghost"
                aria-label={`Move ${clip.label} down`}
                onClick={() => moveClip(idx, 1)}
                disabled={idx === spec.clips.length - 1}
              >
                <ArrowDown className="h-3.5 w-3.5" />
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
