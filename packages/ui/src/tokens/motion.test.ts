import { afterEach, describe, expect, it, vi } from "vitest";
import { getMotionDuration, motionDurations, prefersReducedMotion } from "./motion";

describe("motion tokens", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("returns configured duration when reduced motion is not set", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockReturnValue({ matches: false }),
    );
    expect(prefersReducedMotion()).toBe(false);
    expect(getMotionDuration("normal")).toBe(motionDurations.normal);
    expect(getMotionDuration("fast")).toBe(motionDurations.fast);
  });

  it("returns 0ms when prefers-reduced-motion is enabled", () => {
    vi.stubGlobal(
      "matchMedia",
      vi.fn().mockReturnValue({ matches: true }),
    );
    expect(prefersReducedMotion()).toBe(true);
    expect(getMotionDuration("normal")).toBe(0);
    expect(getMotionDuration("slow")).toBe(0);
  });
});
