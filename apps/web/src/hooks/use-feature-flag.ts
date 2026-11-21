/**
 * React hooks for reading default-OFF client feature flags.
 *
 * Purpose: Provide memoized access to feature flag evaluation in React components.
 */

"use client";

import { useMemo } from "react";

import {
  getFeatureFlags,
  isFeatureEnabled,
  type FeatureFlagKey,
} from "@/lib/feature-flags";

/** Evaluate a single feature flag (defaults to false / OFF). */
export function useFeatureFlag(
  flag: FeatureFlagKey,
  overrides?: Readonly<Record<string, boolean>>,
): boolean {
  return useMemo(() => isFeatureEnabled(flag, overrides), [flag, overrides]);
}

/** Evaluate the full feature-flag map with default-OFF values and optional overrides. */
export function useFeatureFlags(
  overrides?: Readonly<Record<string, boolean>>,
): Record<string, boolean> {
  return useMemo(() => getFeatureFlags(overrides), [overrides]);
}
