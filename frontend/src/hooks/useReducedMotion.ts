"use client";

import { useMediaQuery } from "./useMediaQuery";

/** Live `prefers-reduced-motion` state — reacts if the OS setting changes
 * mid-session, not just a one-time snapshot taken at mount. */
export function usePrefersReducedMotion(): boolean {
  return useMediaQuery("(prefers-reduced-motion: reduce)");
}
