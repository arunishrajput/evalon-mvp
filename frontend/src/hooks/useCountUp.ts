"use client";

import * as React from "react";
import { usePrefersReducedMotion } from "./useReducedMotion";

export interface UseCountUpOptions {
  /** "zero" animates from 0 every time `target` changes (e.g. a hero score
   * shown once). "previous" animates from whatever was last rendered (e.g. a
   * live-updating stat card) and never re-animates from 0. Default "zero". */
  from?: "zero" | "previous";
}

/** Counts up to `target` on mount/change; renders the final value instantly
 * under `prefers-reduced-motion`, and reacts live if that OS setting changes
 * mid-animation rather than only checking it once at mount. */
export function useCountUp(target: number, durationMs: number, options: UseCountUpOptions = {}): number {
  const from = options.from ?? "zero";
  const prefersReducedMotion = usePrefersReducedMotion();
  const [value, setValue] = React.useState(target);
  const fromRef = React.useRef(from === "zero" ? 0 : target);

  React.useEffect(() => {
    if (prefersReducedMotion || fromRef.current === target) {
      setValue(target);
      fromRef.current = target;
      return;
    }
    const start = performance.now();
    const startValue = fromRef.current;
    let raf = 0;
    const tick = (now: number) => {
      const progress = Math.min((now - start) / durationMs, 1);
      const eased = 1 - (1 - progress) ** 3;
      setValue(startValue + (target - startValue) * eased);
      if (progress < 1) {
        raf = requestAnimationFrame(tick);
      } else {
        fromRef.current = target;
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, durationMs, prefersReducedMotion]);

  return value;
}
