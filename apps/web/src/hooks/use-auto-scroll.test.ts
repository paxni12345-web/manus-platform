/**
 * Unit tests for useAutoScroll covering stick-to-bottom math, upward scroll lock, and resume.
 *
 * Purpose: Verify new updates auto-scroll while pinned, pause when user scrolls up, and resume on jump.
 * Constraints: Zero `any`, pure React.createElement inside `.ts` test module, < 110 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { isNearBottom, useAutoScroll } from "./use-auto-scroll";

interface HarnessProps {
  readonly count: number;
  readonly thresholdPx?: number;
}

function ScrollHarness({ count, thresholdPx = 48 }: HarnessProps) {
  const { containerRef, isAtBottom, hasNewContent, onScroll, scrollToBottom } =
    useAutoScroll<HTMLDivElement>([count], { thresholdPx });

  const lines = Array.from({ length: count }, (_, idx) =>
    createElement("p", { key: idx }, `Line ${idx}`),
  );

  return createElement(
    "div",
    null,
    createElement(
      "div",
      { ref: containerRef, "data-testid": "scroll-container", onScroll },
      ...lines,
    ),
    createElement("span", { "data-testid": "at-bottom" }, String(isAtBottom)),
    createElement("span", { "data-testid": "has-new" }, String(hasNewContent)),
    createElement(
      "button",
      { type: "button", onClick: () => scrollToBottom("auto") },
      "Jump",
    ),
  );
}

function setScrollMetrics(
  el: HTMLElement,
  metrics: { scrollTop: number; scrollHeight: number; clientHeight: number },
): void {
  let top = metrics.scrollTop;
  Object.defineProperty(el, "scrollHeight", { configurable: true, get: () => metrics.scrollHeight });
  Object.defineProperty(el, "clientHeight", { configurable: true, get: () => metrics.clientHeight });
  Object.defineProperty(el, "scrollTop", {
    configurable: true,
    get: () => top,
    set: (next: number) => {
      top = next;
    },
  });
}

describe("useAutoScroll", () => {
  afterEach(() => {
    cleanup();
  });

  it("computes isNearBottom accurately around threshold boundaries", () => {
    expect(isNearBottom({ scrollTop: 700, scrollHeight: 1000, clientHeight: 300 })).toBe(true);
    expect(isNearBottom({ scrollTop: 652, scrollHeight: 1000, clientHeight: 300 }, 48)).toBe(true);
    expect(isNearBottom({ scrollTop: 651, scrollHeight: 1000, clientHeight: 300 }, 48)).toBe(false);
    expect(isNearBottom({ scrollTop: 0, scrollHeight: 200, clientHeight: 300 })).toBe(true);
  });

  it("auto-scrolls while pinned, pauses when user scrolls up, and resumes via scrollToBottom", () => {
    const { rerender } = render(createElement(ScrollHarness, { count: 1 }));
    const container = screen.getByTestId("scroll-container");
    const scrollToSpy = vi.fn(({ top }: { top?: number }) => {
      if (typeof top === "number") container.scrollTop = top;
    });
    container.scrollTo = scrollToSpy as unknown as typeof container.scrollTo;

    setScrollMetrics(container, { scrollTop: 300, scrollHeight: 600, clientHeight: 300 });
    act(() => {
      rerender(createElement(ScrollHarness, { count: 2 }));
    });
    expect(container.scrollTop).toBe(600);
    expect(screen.getByTestId("at-bottom")).toHaveTextContent("true");
    expect(screen.getByTestId("has-new")).toHaveTextContent("false");

    setScrollMetrics(container, { scrollTop: 120, scrollHeight: 800, clientHeight: 300 });
    fireEvent.scroll(container);
    expect(screen.getByTestId("at-bottom")).toHaveTextContent("false");

    scrollToSpy.mockClear();
    act(() => {
      rerender(createElement(ScrollHarness, { count: 3 }));
    });
    expect(scrollToSpy).not.toHaveBeenCalled();
    expect(container.scrollTop).toBe(120);
    expect(screen.getByTestId("has-new")).toHaveTextContent("true");

    fireEvent.click(screen.getByRole("button", { name: "Jump" }));
    expect(container.scrollTop).toBe(800);
    expect(screen.getByTestId("at-bottom")).toHaveTextContent("true");
    expect(screen.getByTestId("has-new")).toHaveTextContent("false");
  });
});
