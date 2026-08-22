"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export interface StatCardProps {
  label: string;
  value: number;
  /** Signed change since the previous live update. Omitted (no delta line) when there isn't one yet. */
  delta?: number;
  className?: string;
}

const COUNT_UP_MS = 400;

/** Counts from the previous rendered value to `target` on every change — never re-animates from 0. */
function useCountUp(target: number, durationMs: number): number {
  const [value, setValue] = React.useState(target);
  const fromRef = React.useRef(target);

  React.useEffect(() => {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion || fromRef.current === target) {
      setValue(target);
      fromRef.current = target;
      return;
    }
    const from = fromRef.current;
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min((now - start) / durationMs, 1);
      setValue(Math.round(from + (target - from) * progress));
      if (progress < 1) {
        raf = requestAnimationFrame(tick);
      } else {
        fromRef.current = target;
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, durationMs]);

  return value;
}

/**
 * Five of these make up the dashboard's top row — design system §5. No
 * icons: five icons across five cards is decoration when the label already
 * says what the card is.
 */
export function StatCard({ label, value, delta, className }: StatCardProps) {
  const displayValue = useCountUp(value, COUNT_UP_MS);

  return (
    <div className={cn("rounded-card border border-rule bg-ink-50 p-s4", className)}>
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
        {label}
      </span>
      <div className="font-data mt-s3 tabular-nums text-[32px] font-medium leading-none tracking-[-0.02em] text-txt-hi">
        {displayValue}
      </div>
      {!!delta && (
        <p className="mt-s2 font-data text-[13px] tabular-nums text-txt-mid">
          {delta > 0 ? "▲" : "▼"} {Math.abs(delta)} since last update
        </p>
      )}
    </div>
  );
}
