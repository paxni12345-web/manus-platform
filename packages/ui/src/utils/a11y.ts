"use client";

import { useId } from "react";

/**
 * Generates a stable, collision-free DOM id with an optional prefix.
 */
export function useStableId(prefix = "ui", providedId?: string): string {
  const reactId = useId();
  return providedId ?? `${prefix}-${reactId.replace(/:/g, "")}`;
}

/**
 * Builds space-separated aria-describedby attribute value from optional ids.
 */
export function mergeAriaIds(...ids: Array<string | undefined | null | false>): string | undefined {
  const filtered = ids.filter((id): id is string => Boolean(id));
  return filtered.length > 0 ? filtered.join(" ") : undefined;
}

/**
 * Announces a message to screen readers via a shared offscreen live region.
 */
export function announce(
  message: string,
  politeness: "polite" | "assertive" = "polite",
): void {
  if (typeof document === "undefined" || !message) return;
  const regionId = `ui-live-region-${politeness}`;
  let region = document.getElementById(regionId);
  if (!region) {
    region = document.createElement("div");
    region.id = regionId;
    region.setAttribute("role", politeness === "assertive" ? "alert" : "status");
    region.setAttribute("aria-live", politeness);
    region.setAttribute("aria-atomic", "true");
    region.style.position = "absolute";
    region.style.width = "1px";
    region.style.height = "1px";
    region.style.overflow = "hidden";
    region.style.clip = "rect(0 0 0 0)";
    region.style.whiteSpace = "nowrap";
    document.body.appendChild(region);
  }
  region.textContent = "";
  requestAnimationFrame(() => {
    if (region) region.textContent = message;
  });
}
