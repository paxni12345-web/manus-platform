/**
 * Motion duration and easing tokens with prefers-reduced-motion support.
 */

export const motionDurations = {
  instant: 0,
  fast: 120,
  normal: 200,
  slow: 320,
} as const;

export const motionEasings = {
  standard: "cubic-bezier(0.2, 0, 0, 1)",
  decelerate: "cubic-bezier(0, 0, 0.2, 1)",
  accelerate: "cubic-bezier(0.4, 0, 1, 1)",
} as const;

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function getMotionDuration(
  preset: keyof typeof motionDurations = "normal",
): number {
  return prefersReducedMotion() ? 0 : motionDurations[preset];
}
