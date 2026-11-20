/**
 * Stick-to-bottom auto-scroll hook for streaming chat timelines and terminal logs.
 *
 * Purpose: Follow newly appended content unless the user manually scrolls upward to inspect history.
 * Exposes pure bottom-proximity calculation, scroll handler, new-content badge flag, and jump trigger.
 */

"use client";

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";

export interface ScrollMetrics {
  readonly scrollTop: number;
  readonly scrollHeight: number;
  readonly clientHeight: number;
}

export interface UseAutoScrollOptions {
  readonly thresholdPx?: number;
  readonly enabled?: boolean;
}

export interface UseAutoScrollResult<T extends HTMLElement> {
  readonly containerRef: RefObject<T | null>;
  readonly isAtBottom: boolean;
  readonly hasNewContent: boolean;
  readonly onScroll: () => void;
  readonly scrollToBottom: (behavior?: ScrollBehavior) => void;
}

const DEFAULT_THRESHOLD_PX = 48;

/** Return true when scroll viewport sits within thresholdPx of the bottom edge. */
export function isNearBottom(metrics: ScrollMetrics, thresholdPx = DEFAULT_THRESHOLD_PX): boolean {
  const distanceFromBottom = metrics.scrollHeight - (metrics.scrollTop + metrics.clientHeight);
  return distanceFromBottom <= Math.max(0, thresholdPx);
}

function depsChanged(prev: readonly unknown[], next: readonly unknown[]): boolean {
  if (prev.length !== next.length) return true;
  for (let i = 0; i < next.length; i += 1) {
    if (!Object.is(prev[i], next[i])) return true;
  }
  return false;
}

/** Track bottom-pinning state and automatically scroll container when dependencies change. */
export function useAutoScroll<T extends HTMLElement = HTMLDivElement>(
  deps: readonly unknown[] = [],
  options: UseAutoScrollOptions = {},
): UseAutoScrollResult<T> {
  const thresholdPx = options.thresholdPx ?? DEFAULT_THRESHOLD_PX;
  const enabled = options.enabled ?? true;

  const containerRef = useRef<T | null>(null);
  const pinnedRef = useRef(true);
  const mountedRef = useRef(false);
  const prevDepsRef = useRef<readonly unknown[]>(deps);

  const [isAtBottom, setIsAtBottom] = useState(true);
  const [hasNewContent, setHasNewContent] = useState(false);

  const syncFromContainer = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const near = isNearBottom(
      { scrollTop: el.scrollTop, scrollHeight: el.scrollHeight, clientHeight: el.clientHeight },
      thresholdPx,
    );
    pinnedRef.current = near;
    setIsAtBottom(near);
    if (near) {
      setHasNewContent(false);
    }
  }, [thresholdPx]);

  const scrollToBottom = useCallback((behavior: ScrollBehavior = "smooth") => {
    const el = containerRef.current;
    if (!el) return;
    pinnedRef.current = true;
    setIsAtBottom(true);
    setHasNewContent(false);
    if (typeof el.scrollTo === "function") {
      el.scrollTo({ top: el.scrollHeight, behavior });
    }
    el.scrollTop = el.scrollHeight;
  }, []);

  useEffect(() => {
    if (!enabled) return;
    const el = containerRef.current;
    if (!el) return;

    if (!mountedRef.current) {
      mountedRef.current = true;
      prevDepsRef.current = deps;
      el.scrollTop = el.scrollHeight;
      return;
    }

    if (!depsChanged(prevDepsRef.current, deps)) return;
    prevDepsRef.current = deps;

    if (pinnedRef.current) {
      if (typeof el.scrollTo === "function") {
        el.scrollTo({ top: el.scrollHeight, behavior: "auto" });
      }
      el.scrollTop = el.scrollHeight;
      setHasNewContent(false);
    } else {
      setHasNewContent(true);
    }
  });

  return {
    containerRef,
    isAtBottom,
    hasNewContent,
    onScroll: syncFromContainer,
    scrollToBottom,
  };
}
