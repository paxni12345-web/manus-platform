/**
 * Responsive CSS media-query listener hook and breakpoint convenience wrappers.
 *
 * Purpose: Provide SSR-safe viewport and reduced-motion detection matching AppShell breakpoints.
 * Constraints: Zero `any`, avoids hydration mismatch by initializing after mount, < 70 LOC.
 */

"use client";

import { useEffect, useState } from "react";

/** Subscribe reactively to a CSS media query string with SSR-safe initial state. */
export function useMediaQuery(query: string, defaultValue = false): boolean {
  const [matches, setMatches] = useState(defaultValue);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }

    const mediaQueryList = window.matchMedia(query);
    setMatches(mediaQueryList.matches);

    const handleChange = (event: MediaQueryListEvent): void => {
      setMatches(event.matches);
    };

    mediaQueryList.addEventListener("change", handleChange);
    return () => mediaQueryList.removeEventListener("change", handleChange);
  }, [query]);

  return matches;
}

/** Return true on mobile viewports below Tailwind's `md` breakpoint (`< 768px`). */
export function useIsMobile(): boolean {
  return useMediaQuery("(max-width: 767px)");
}

/** Return true on tablet viewports between `768px` and `1023px`. */
export function useIsTablet(): boolean {
  return useMediaQuery("(min-width: 768px) and (max-width: 1023px)");
}

/** Return true when the user requests reduced motion in OS accessibility settings. */
export function usePrefersReducedMotion(): boolean {
  return useMediaQuery("(prefers-reduced-motion: reduce)");
}
