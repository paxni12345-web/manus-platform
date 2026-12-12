/**
 * Session recording playback component with play/pause, timeline scrubber, and speed selector.
 *
 * Purpose: Replay recorded browser/computer frames or video streams with accessible controls.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { Film, Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface RecordingFrame {
  readonly tsSeconds: number;
  readonly src: string;
}

export interface RecordingPlayerProps {
  readonly frames?: readonly RecordingFrame[];
  readonly durationSeconds: number;
  readonly playbackRates?: readonly number[];
  readonly onSeek?: (seconds: number) => void;
  readonly className?: string;
}

function formatTime(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

/** Interactive player for recorded browser/sandbox sessions. */
export function RecordingPlayer({
  frames = [],
  durationSeconds,
  playbackRates = [0.5, 1, 1.5, 2],
  onSeek,
  className,
}: RecordingPlayerProps) {
  const safeDuration = Math.max(0, durationSeconds);
  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [rate, setRate] = useState(1);

  useEffect(() => {
    if (!playing || safeDuration <= 0) return;

    const intervalMs = Math.max(100, Math.round(1000 / rate));
    const timer = setInterval(() => {
      setCurrentTime((prev) => {
        if (prev + 1 >= safeDuration) {
          setPlaying(false);
          return safeDuration;
        }
        return prev + 1;
      });
    }, intervalMs);

    return () => clearInterval(timer);
  }, [playing, rate, safeDuration]);

  const activeFrame = frames.reduce<RecordingFrame | null>((best, frame) => {
    if (frame.tsSeconds <= currentTime && (!best || frame.tsSeconds >= best.tsSeconds)) {
      return frame;
    }
    return best;
  }, null);

  const handleSeek = (next: number): void => {
    const clamped = Math.min(safeDuration, Math.max(0, next));
    setCurrentTime(clamped);
    onSeek?.(clamped);
  };

  return (
    <section
      aria-label="Session recording player"
      className={twMerge(
        clsx(
          "flex flex-col overflow-hidden rounded-xl border border-border bg-surface text-text shadow-panel",
          className,
        ),
      )}
    >
      <div className="flex min-h-[220px] items-center justify-center bg-slate-950">
        {activeFrame ? (
          // eslint-disable-next-line @next/next/no-img-element -- dynamic/blob/data-URL recording frame
          <img
            src={activeFrame.src}
            alt={`Recording frame at ${formatTime(currentTime)}`}
            className="max-h-[420px] w-full object-contain"
          />
        ) : (
          <div className="flex flex-col items-center gap-2 text-xs text-slate-400">
            <Film className="h-8 w-8 opacity-60" aria-hidden="true" />
            <span>No recording frame at {formatTime(currentTime)}</span>
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3 border-t border-border bg-surface-elevated px-3 py-2.5">
        <Button
          variant="secondary"
          size="sm"
          aria-label={playing ? "Pause recording" : "Play recording"}
          leftIcon={playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          onClick={() => setPlaying((p) => !p)}
        >
          {playing ? "Pause" : "Play"}
        </Button>

        <input
          type="range"
          min={0}
          max={safeDuration}
          value={currentTime}
          aria-label="Recording timeline"
          onChange={(e) => handleSeek(Number(e.target.value))}
          className="min-w-[8rem] flex-1 accent-primary"
        />

        <span className="font-mono text-xs text-text-muted">
          {formatTime(currentTime)} / {formatTime(safeDuration)}
        </span>

        <select
          aria-label="Playback speed"
          value={rate}
          onChange={(e) => setRate(Number(e.target.value))}
          className="rounded-md border border-border bg-surface px-2 py-1 text-xs text-text focus:border-primary focus:outline-none"
        >
          {playbackRates.map((r) => (
            <option key={r} value={r}>
              {r}x
            </option>
          ))}
        </select>
      </div>
    </section>
  );
}
