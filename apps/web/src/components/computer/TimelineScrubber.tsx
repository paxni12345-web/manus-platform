/**
 * Time-travel replay scrubber bar with play/pause, speed toggle, range slider, and Back-to-Live action.
 *
 * Purpose: Let users scrub step-by-step through historical SSE task events and return to live view.
 * Constraints: Zero `any`, accessible slider & toolbar controls, < 160 LOC.
 */

"use client";

import { clsx } from "clsx";
import { ChevronLeft, ChevronRight, History, Pause, Play, Radio } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { useReplay } from "@/hooks/use-replay";
import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface TimelineScrubberProps {
  readonly taskId?: string | null;
  readonly locale?: Locale;
  readonly showReplayButton?: boolean;
  readonly className?: string;
}

const TERMINAL_STATUSES = new Set(["done", "failed", "cancelled"]);

/** Replay toolbar for stepping through captured task events and jumping back to live execution. */
export function TimelineScrubber({
  taskId,
  locale: localeProp,
  showReplayButton,
  className,
}: TimelineScrubberProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const taskStatus = useTaskStore((s) => s.execution.status);
  const locale = localeProp ?? storeLocale;

  const {
    replayMode,
    currentIndex,
    totalEvents,
    isPlaying,
    speed,
    loading,
    error,
    loadReplay,
    seekToIndex,
    stepBackward,
    stepForward,
    pause,
    togglePlay,
    cycleSpeed,
    jumpToLive,
  } = useReplay({ taskId, locale });

  const canOfferReplay = Boolean(
    showReplayButton || (replayMode === "live" && TERMINAL_STATUSES.has(taskStatus)),
  );

  if (replayMode !== "replay" && !canOfferReplay && !error) {
    return null;
  }

  if (replayMode !== "replay") {
    return (
      <div
        role="region"
        aria-label={t("computer.timeline.replayMode", locale)}
        className={clsx(
          "flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface-elevated/70 px-3 py-2",
          className,
        )}
      >
        <div className="flex items-center gap-2 text-xs text-text-muted">
          <Radio className="h-3.5 w-3.5 text-success" aria-hidden="true" />
          <span>{t("computer.timeline.live", locale)}</span>
          {error && <span role="alert" className="text-danger">{error}</span>}
        </div>
        <Button
          type="button"
          size="sm"
          variant="outline"
          loading={loading}
          onClick={() => void loadReplay()}
          leftIcon={<History className="h-3.5 w-3.5" aria-hidden="true" />}
        >
          {t("task.actions.replay", locale)}
        </Button>
      </div>
    );
  }

  const sliderMax = Math.max(0, totalEvents - 1);
  const sliderVal = currentIndex < 0 ? 0 : Math.min(sliderMax, currentIndex);
  const displayStep = totalEvents === 0 ? 0 : sliderVal + 1;
  const stepLabel = t("computer.timeline.stepOf", locale, {
    current: displayStep,
    total: totalEvents,
  });

  return (
    <div
      role="region"
      aria-label={t("computer.timeline.replayMode", locale)}
      className={clsx(
        "flex flex-col gap-2 border-t border-border bg-surface-elevated/85 px-3 py-2.5",
        className,
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className="inline-flex items-center gap-1 rounded-full border border-warning/40 bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">
            <History className="h-3 w-3" aria-hidden="true" />
            {t("computer.timeline.replayMode", locale)}
          </span>
          <span className="text-xs font-medium tabular-nums text-text-muted">{stepLabel}</span>
        </div>

        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            size="icon"
            variant="ghost"
            disabled={totalEvents === 0 || sliderVal <= 0}
            aria-label="Previous event"
            onClick={() => {
              pause();
              stepBackward();
            }}
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </Button>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            disabled={totalEvents <= 1}
            aria-label={t(isPlaying ? "computer.timeline.pause" : "computer.timeline.play", locale)}
            onClick={togglePlay}
            leftIcon={isPlaying
              ? <Pause className="h-3.5 w-3.5" aria-hidden="true" />
              : <Play className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {t(isPlaying ? "computer.timeline.pause" : "computer.timeline.play", locale)}
          </Button>
          <Button
            type="button"
            size="icon"
            variant="ghost"
            disabled={totalEvents === 0 || sliderVal >= sliderMax}
            aria-label="Next event"
            onClick={() => {
              pause();
              stepForward();
            }}
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            aria-label={`Playback speed ${speed}x`}
            onClick={cycleSpeed}
          >
            {t("computer.timeline.speed", locale, { rate: speed })}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="primary"
            onClick={jumpToLive}
            leftIcon={<Radio className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {t("task.actions.backToLive", locale)}
          </Button>
        </div>
      </div>

      <input
        type="range"
        min={0}
        max={sliderMax}
        step={1}
        value={sliderVal}
        disabled={totalEvents <= 1}
        aria-label={t("computer.timeline.replayMode", locale)}
        aria-valuetext={stepLabel}
        onChange={(e) => {
          pause();
          seekToIndex(Number(e.target.value));
        }}
        className="h-1.5 w-full cursor-pointer accent-primary disabled:cursor-not-allowed disabled:opacity-50"
      />
    </div>
  );
}
