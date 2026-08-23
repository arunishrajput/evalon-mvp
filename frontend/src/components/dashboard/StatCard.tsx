"use client";

import { cn } from "@/lib/utils";
import { useCountUp } from "@/hooks/useCountUp";

export interface StatCardProps {
  label: string;
  value: number;
  /** Signed change since the previous live update. Omitted (no delta line) when there isn't one yet. */
  delta?: number;
  className?: string;
}

const COUNT_UP_MS = 400;

/**
 * Five of these make up the dashboard's top row — design system §5. No
 * icons: five icons across five cards is decoration when the label already
 * says what the card is.
 */
export function StatCard({ label, value, delta, className }: StatCardProps) {
  const displayValue = useCountUp(value, COUNT_UP_MS, { from: "previous" });

  return (
    <div
      className={cn(
        "evalon-stamp rounded-card border-2 border-rule bg-ink-50 p-s4 hover:border-pop",
        className,
      )}
      style={{ "--stamp-color": "var(--signal-glow)" } as React.CSSProperties}
    >
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
        {label}
      </span>
      <div className="font-display mt-s3 tabular-nums text-[34px] font-bold leading-none tracking-[-0.02em] text-txt-hi">
        {Math.round(displayValue)}
      </div>
      {!!delta && (
        <p className="mt-s2 font-data text-[13px] tabular-nums text-txt-mid">
          {delta > 0 ? "▲" : "▼"} {Math.abs(delta)} since last update
        </p>
      )}
    </div>
  );
}
