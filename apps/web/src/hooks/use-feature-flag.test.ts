/**
 * Unit tests for useFeatureFlag and useFeatureFlags hooks.
 *
 * Purpose: Verify default-OFF behavior, explicit overrides, and NEXT_PUBLIC_FF_* env support.
 */

import { renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { useFeatureFlag, useFeatureFlags } from "./use-feature-flag";

describe("useFeatureFlag", () => {
  const originalEnv = process.env.NEXT_PUBLIC_FF_CONNECTORS;

  afterEach(() => {
    if (originalEnv === undefined) {
      delete process.env.NEXT_PUBLIC_FF_CONNECTORS;
    } else {
      process.env.NEXT_PUBLIC_FF_CONNECTORS = originalEnv;
    }
  });

  it("defaults known and unknown flags to false (OFF)", () => {
    const { result: known } = renderHook(() => useFeatureFlag("connectors"));
    const { result: unknownFlag } = renderHook(() => useFeatureFlag("non_existent_flag"));

    expect(known.current).toBe(false);
    expect(unknownFlag.current).toBe(false);
  });

  it("respects explicit overrides over defaults", () => {
    const { result } = renderHook(() =>
      useFeatureFlag("connectors", { connectors: true }),
    );
    expect(result.current).toBe(true);
  });

  it("reads NEXT_PUBLIC_FF_* environment variables when no override is passed", () => {
    process.env.NEXT_PUBLIC_FF_CONNECTORS = "true";
    const { result } = renderHook(() => useFeatureFlag("connectors"));
    expect(result.current).toBe(true);
  });

  it("returns full flag map from useFeatureFlags with overrides", () => {
    const { result } = renderHook(() =>
      useFeatureFlags({ takeover: true, privacy: true }),
    );
    expect(result.current.takeover).toBe(true);
    expect(result.current.privacy).toBe(true);
    expect(result.current.skills).toBe(false);
  });
});
