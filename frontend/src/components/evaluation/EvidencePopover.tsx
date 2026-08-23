"use client";

import * as React from "react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { AgentAbstainedBadge } from "@/components/degradation/AgentAbstainedBadge";

const HOVER_OPEN_DELAY_MS = 200;

export interface EvidencePopoverProps {
  label: string;
  score: number;
  evidence: string[];
  derivation: "ai" | "fallback";
  onExpand?: () => void;
  children: React.ReactNode;
}

/**
 * One popover component, five mount points (radar axes, criterion rows,
 * leaderboard cells, comparison cells, Verdict cards) — design system §5.
 * Hover after 200ms on desktop, tap on touch (Radix's own click trigger
 * covers touch for free).
 */
export function EvidencePopover({ label, score, evidence, derivation, onExpand, children }: EvidencePopoverProps) {
  const [open, setOpen] = React.useState(false);
  const timeoutRef = React.useRef<ReturnType<typeof setTimeout>>();

  const openWithDelay = () => {
    window.clearTimeout(timeoutRef.current);
    timeoutRef.current = setTimeout(() => setOpen(true), HOVER_OPEN_DELAY_MS);
  };

  const closeNow = () => {
    window.clearTimeout(timeoutRef.current);
    setOpen(false);
  };

  React.useEffect(() => () => window.clearTimeout(timeoutRef.current), []);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <button
          type="button"
          onMouseEnter={openWithDelay}
          onMouseLeave={closeNow}
          className="block w-full origin-center cursor-pointer border-0 bg-transparent p-0 text-left transition-transform duration-fast ease-evalon hover:scale-[1.015]"
        >
          {children}
        </button>
      </PopoverTrigger>
      <PopoverContent onMouseEnter={() => window.clearTimeout(timeoutRef.current)} onMouseLeave={closeNow}>
        <div className="flex items-center justify-between gap-s2">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
            {label}
          </span>
          {derivation === "fallback" && <AgentAbstainedBadge />}
        </div>
        <div className="mt-s2 font-display text-[22px] font-bold leading-none tracking-[-0.01em] text-txt-hi">
          {score.toFixed(1)} <span className="text-[13px] font-normal text-txt-lo">/ 100</span>
        </div>
        <div className="my-s3 h-px bg-rule" />
        <div className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
          {derivation === "fallback" ? "Measured signals" : "Top findings"}
        </div>
        <ul className="mt-s2 space-y-s1">
          {evidence.map((item) => (
            <li key={item} className="font-data text-[13px] leading-[1.4] text-txt-mid" title={item}>
              · {item}
            </li>
          ))}
        </ul>
        {onExpand && (
          <>
            <div className="my-s3 h-px bg-rule" />
            <button
              type="button"
              onClick={onExpand}
              className="group font-prose text-[13px] font-semibold leading-[1.55] text-pop-dim hover:underline"
            >
              View full analysis{" "}
              <span className="inline-block transition-transform duration-fast ease-evalon group-hover:translate-x-0.5">
                →
              </span>
            </button>
          </>
        )}
      </PopoverContent>
    </Popover>
  );
}
