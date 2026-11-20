/**
 * Time-travel replay hook for loading task event timelines, scrubbing by seq, and controlling playback.
 *
 * Purpose: Drive TimelineScrubber and Replay Mode deterministically via useTaskStore.
 * Constraints: Zero `any`, speed multipliers 1x/2x/4x, clean timer cleanup, < 180 LOC.
 */

"use client";

import type { AnyEvent } from "@agent/contracts";
import { useCallback, useEffect, useState } from "react";

import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export type ReplaySpeed = 1 | 2 | 4;

export interface UseReplayOptions {
  readonly taskId?: string | null;
  readonly locale?: Locale;
  readonly baseIntervalMs?: number;
}

export interface UseReplayResult {
  readonly events: readonly AnyEvent[];
  readonly replayMode: "live" | "replay";
  readonly currentSeq: number | null;
  readonly currentIndex: number;
  readonly totalEvents: number;
  readonly isPlaying: boolean;
  readonly speed: ReplaySpeed;
  readonly loading: boolean;
  readonly error: string | null;
  readonly loadReplay: (overrideTaskId?: string | null) => Promise<boolean>;
  readonly seekToSeq: (seq: number) => void;
  readonly seekToIndex: (index: number) => void;
  readonly stepForward: () => void;
  readonly stepBackward: () => void;
  readonly play: () => void;
  readonly pause: () => void;
  readonly togglePlay: () => void;
  readonly setSpeed: (speed: ReplaySpeed) => void;
  readonly cycleSpeed: () => void;
  readonly jumpToLive: () => void;
}

const SPEED_ORDER: readonly ReplaySpeed[] = [1, 2, 4];

/** Hook managing task timeline replay state, playback timer, and return-to-live transition. */
export function useReplay(options: UseReplayOptions = {}): UseReplayResult {
  const storeLocale = useUiStore((s) => s.locale);
  const storeTaskId = useTaskStore((s) => s.execution.taskId ?? s.activeTask?.id ?? null);
  const replayMode = useTaskStore((s) => s.replayMode);
  const events = useTaskStore((s) => s.replayEvents);
  const currentSeq = useTaskStore((s) => s.replayCursorSeq);
  const loadReplayTimeline = useTaskStore((s) => s.loadReplayTimeline);
  const seekReplay = useTaskStore((s) => s.seekReplay);
  const returnToLive = useTaskStore((s) => s.returnToLive);

  const locale = options.locale ?? storeLocale;
  const resolvedTaskId = options.taskId ?? storeTaskId;
  const baseIntervalMs = options.baseIntervalMs ?? 800;

  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<ReplaySpeed>(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currentIndex = currentSeq === null
    ? -1
    : events.findIndex((evt) => evt.seq === currentSeq);

  const loadReplay = useCallback(async (overrideTaskId?: string | null): Promise<boolean> => {
    const targetId = overrideTaskId ?? resolvedTaskId;
    if (!targetId) {
      setError(t("common.unknownError", locale));
      return false;
    }
    setLoading(true);
    setError(null);
    setIsPlaying(false);
    try {
      const response = await apiClient.getTaskReplay(targetId);
      const sorted = [...response.events].sort((a, b) => a.seq - b.seq);
      const lastSeq = sorted.length > 0 ? (sorted[sorted.length - 1]?.seq ?? null) : null;
      loadReplayTimeline(sorted, lastSeq);
      return true;
    } catch (err) {
      setError(err instanceof Error && err.message ? err.message : t("common.unknownError", locale));
      return false;
    } finally {
      setLoading(false);
    }
  }, [loadReplayTimeline, locale, resolvedTaskId]);

  const seekToSeq = useCallback((seq: number): void => {
    seekReplay(seq);
  }, [seekReplay]);

  const seekToIndex = useCallback((index: number): void => {
    if (events.length === 0) return;
    const clamped = Math.max(0, Math.min(events.length - 1, Math.trunc(index)));
    const target = events[clamped];
    if (target) {
      seekReplay(target.seq);
    }
  }, [events, seekReplay]);

  const stepForward = useCallback((): void => {
    if (events.length === 0) return;
    const nextIdx = currentIndex < 0 ? 0 : Math.min(events.length - 1, currentIndex + 1);
    const target = events[nextIdx];
    if (target) seekReplay(target.seq);
  }, [currentIndex, events, seekReplay]);

  const stepBackward = useCallback((): void => {
    if (events.length === 0) return;
    const prevIdx = currentIndex <= 0 ? 0 : currentIndex - 1;
    const target = events[prevIdx];
    if (target) seekReplay(target.seq);
  }, [currentIndex, events, seekReplay]);

  const pause = useCallback((): void => {
    setIsPlaying(false);
  }, []);

  const play = useCallback((): void => {
    if (replayMode !== "replay" || events.length <= 1) return;
    if (currentIndex < 0 || currentIndex >= events.length - 1) {
      const first = events[0];
      if (first) seekReplay(first.seq);
    }
    setIsPlaying(true);
  }, [currentIndex, events, replayMode, seekReplay]);

  const togglePlay = useCallback((): void => {
    if (isPlaying) {
      pause();
    } else {
      play();
    }
  }, [isPlaying, pause, play]);

  const cycleSpeed = useCallback((): void => {
    setSpeed((prev) => {
      const idx = SPEED_ORDER.indexOf(prev);
      return SPEED_ORDER[(idx + 1) % SPEED_ORDER.length] ?? 1;
    });
  }, []);

  const jumpToLive = useCallback((): void => {
    setIsPlaying(false);
    returnToLive();
  }, [returnToLive]);

  useEffect(() => {
    if (!isPlaying || replayMode !== "replay") return;
    const delayMs = Math.max(50, Math.round(baseIntervalMs / speed));
    const timer = setInterval(() => {
      const state = useTaskStore.getState();
      if (state.replayMode !== "replay" || state.replayEvents.length === 0) {
        setIsPlaying(false);
        return;
      }
      const idx = state.replayEvents.findIndex((evt) => evt.seq === state.replayCursorSeq);
      const nextIdx = idx < 0 ? 0 : idx + 1;
      const nextEvt = state.replayEvents[nextIdx];
      if (!nextEvt) {
        setIsPlaying(false);
        return;
      }
      state.seekReplay(nextEvt.seq);
      if (nextIdx >= state.replayEvents.length - 1) {
        setIsPlaying(false);
      }
    }, delayMs);

    return () => clearInterval(timer);
  }, [baseIntervalMs, isPlaying, replayMode, speed]);

  return {
    events,
    replayMode,
    currentSeq,
    currentIndex,
    totalEvents: events.length,
    isPlaying,
    speed,
    loading,
    error,
    loadReplay,
    seekToSeq,
    seekToIndex,
    stepForward,
    stepBackward,
    play,
    pause,
    togglePlay,
    setSpeed,
    cycleSpeed,
    jumpToLive,
  };
}
