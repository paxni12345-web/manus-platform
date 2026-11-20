/**
 * Zustand store managing the active task, live SSE event state, and replay scrubber state.
 *
 * Purpose: Wrap pure event-reducer transitions for reactive React components and hooks.
 * Coordinates live streaming vs replay scrubbing cursor without losing buffered events.
 */

import type { AnyEvent, TaskDetailResponse } from "@agent/contracts";
import { create } from "zustand";

import {
  applyTaskEvent,
  createInitialTaskExecutionState,
  reduceTaskEvents,
  sliceReplayState,
  type TaskExecutionState,
} from "@/lib/event-reducer";

export type TaskViewMode = "live" | "replay";

export interface TaskStoreState {
  readonly activeTask: TaskDetailResponse | null;
  readonly execution: TaskExecutionState;
  readonly replayMode: TaskViewMode;
  readonly replayEvents: readonly AnyEvent[];
  readonly replayCursorSeq: number | null;
  readonly isStreaming: boolean;
  readonly streamError: string | null;
}

export interface TaskStoreActions {
  readonly setActiveTask: (task: TaskDetailResponse | null) => void;
  readonly applyEvent: (event: AnyEvent) => void;
  readonly applyEvents: (events: readonly AnyEvent[]) => void;
  readonly loadReplayTimeline: (events: readonly AnyEvent[], cursorSeq?: number | null) => void;
  readonly seekReplay: (seq: number) => void;
  readonly returnToLive: () => void;
  readonly setStreaming: (streaming: boolean, error?: string | null) => void;
  readonly reset: () => void;
}

export type TaskStore = TaskStoreState & TaskStoreActions;

function mergeSortedEvents(existing: readonly AnyEvent[], incoming: readonly AnyEvent[]): readonly AnyEvent[] {
  if (incoming.length === 0) return existing;
  const bySeq = new Map<number, AnyEvent>();
  for (const ev of existing) bySeq.set(ev.seq, ev);
  for (const ev of incoming) {
    if (!bySeq.has(ev.seq)) bySeq.set(ev.seq, ev);
  }
  return Array.from(bySeq.values()).sort((a, b) => a.seq - b.seq);
}

function buildBaselineFromTask(task: TaskDetailResponse | null): TaskExecutionState {
  if (!task) return createInitialTaskExecutionState();
  const base = createInitialTaskExecutionState(task.id, task.status);
  return {
    ...base,
    mode: task.mode,
    plan: task.plan ?? base.plan,
    files: task.deliverables,
    deliverables: task.deliverables,
  };
}

const initialState: TaskStoreState = {
  activeTask: null,
  execution: createInitialTaskExecutionState(),
  replayMode: "live",
  replayEvents: [],
  replayCursorSeq: null,
  isStreaming: false,
  streamError: null,
};

export const useTaskStore = create<TaskStore>((set) => ({
  ...initialState,

  setActiveTask: (task) =>
    set(() => ({
      activeTask: task,
      execution: buildBaselineFromTask(task),
      replayMode: "live",
      replayEvents: [],
      replayCursorSeq: null,
      streamError: null,
    })),

  applyEvent: (event) =>
    set((state) => {
      const replayEvents = mergeSortedEvents(state.replayEvents, [event]);
      const execution =
        state.replayMode === "live"
          ? applyTaskEvent(state.execution, event)
          : state.execution;
      return {
        replayEvents,
        execution,
        activeTask: state.activeTask
          ? { ...state.activeTask, status: execution.status, plan: execution.plan }
          : null,
      };
    }),

  applyEvents: (events) =>
    set((state) => {
      if (events.length === 0) return state;
      const replayEvents = mergeSortedEvents(state.replayEvents, events);
      const execution =
        state.replayMode === "live"
          ? reduceTaskEvents(events, state.execution)
          : state.execution;
      return {
        replayEvents,
        execution,
        activeTask: state.activeTask
          ? { ...state.activeTask, status: execution.status, plan: execution.plan }
          : null,
      };
    }),

  loadReplayTimeline: (events, cursorSeq = null) =>
    set((state) => {
      const sorted = mergeSortedEvents([], events);
      const maxSeq = sorted[sorted.length - 1]?.seq ?? 0;
      const targetSeq = cursorSeq ?? maxSeq;
      const baseline = buildBaselineFromTask(state.activeTask);
      return {
        replayMode: "replay",
        replayEvents: sorted,
        replayCursorSeq: targetSeq,
        execution: sliceReplayState(sorted, targetSeq, baseline),
      };
    }),

  seekReplay: (seq) =>
    set((state) => {
      const clampedSeq = Math.max(0, seq);
      const baseline = buildBaselineFromTask(state.activeTask);
      return {
        replayMode: "replay",
        replayCursorSeq: clampedSeq,
        execution: sliceReplayState(state.replayEvents, clampedSeq, baseline),
      };
    }),

  returnToLive: () =>
    set((state) => {
      const baseline = buildBaselineFromTask(state.activeTask);
      return {
        replayMode: "live",
        replayCursorSeq: null,
        execution: reduceTaskEvents(state.replayEvents, baseline),
      };
    }),

  setStreaming: (streaming, error = null) =>
    set(() => ({
      isStreaming: streaming,
      streamError: error,
    })),

  reset: () => set(() => ({ ...initialState, execution: createInitialTaskExecutionState() })),
}));
