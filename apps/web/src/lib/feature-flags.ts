/**
 * Client-side UI feature flag helper.
 *
 * Purpose: Gate all new extension UI features behind default-OFF flags.
 * Supports explicit overrides, NEXT_PUBLIC_FF_* environment variables, and safe defaults.
 */

export const FEATURE_FLAG_KEYS = [
  "connectors",
  "skills",
  "memory",
  "knowledge",
  "schedules",
  "templates",
  "org",
  "notifications",
  "privacy",
  "takeover",
  "command_palette",
  "wide_research",
  "citations",
  "analytics",
  "onboarding",
] as const;

export type FeatureFlagKey = (typeof FEATURE_FLAG_KEYS)[number] | (string & {});

export const DEFAULT_FEATURE_FLAGS: Readonly<Record<string, boolean>> = Object.freeze({
  connectors: false,
  skills: false,
  memory: false,
  knowledge: false,
  schedules: false,
  templates: false,
  org: false,
  notifications: false,
  privacy: false,
  takeover: false,
  command_palette: false,
  wide_research: false,
  citations: false,
  analytics: false,
  onboarding: false,
});

function readEnvFlag(flag: string): boolean | undefined {
  if (typeof process === "undefined" || !process.env) return undefined;
  const envKey = `NEXT_PUBLIC_FF_${flag.toUpperCase().replace(/[^A-Z0-9]/g, "_")}`;
  const raw = process.env[envKey];
  if (raw === "true" || raw === "1") return true;
  if (raw === "false" || raw === "0") return false;
  return undefined;
}

/** Check whether a UI feature flag is enabled; defaults to false (off). */
export function isFeatureEnabled(
  flag: FeatureFlagKey,
  overrides?: Readonly<Record<string, boolean>>,
): boolean {
  if (overrides && Object.prototype.hasOwnProperty.call(overrides, flag)) {
    return Boolean(overrides[flag]);
  }
  const envVal = readEnvFlag(flag);
  if (envVal !== undefined) return envVal;
  return DEFAULT_FEATURE_FLAGS[flag] ?? false;
}

/** Resolve the full feature-flag map with default-OFF values and optional overrides. */
export function getFeatureFlags(
  overrides?: Readonly<Record<string, boolean>>,
): Record<string, boolean> {
  const result: Record<string, boolean> = {};
  for (const key of FEATURE_FLAG_KEYS) {
    result[key] = isFeatureEnabled(key, overrides);
  }
  if (overrides) {
    for (const [k, v] of Object.entries(overrides)) {
      result[k] = Boolean(v);
    }
  }
  return result;
}
