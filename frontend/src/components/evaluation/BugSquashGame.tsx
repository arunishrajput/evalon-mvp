"use client";

import * as React from "react";
import { usePrefersReducedMotion } from "@/hooks/useReducedMotion";
import { cn } from "@/lib/utils";

const SPAWN_INTERVAL_MS = 850;
const BUG_LIFETIME_MS = 1500;
const MAX_LIVE_BUGS = 4;
const BUG_EMOJI = ["🐛", "🪲", "🐞"] as const;

interface LiveBug {
  id: number;
  xPct: number;
  yPct: number;
  emoji: string;
}

let nextBugId = 0;

/**
 * A small click-the-bug distraction for the minute or two an evaluation
 * spends in the pipeline — mounted by `ProgressStream` only while a run is
 * actively in progress. Plain React state + CSS keyframes, no game library:
 * this is a waiting-room toy, not a product surface, so it stays proportional
 * to that. Squashing has no effect on the real evaluation — it's flavor, not
 * a shortcut or a stall.
 */
export function BugSquashGame({ className }: { className?: string }) {
  const reducedMotion = usePrefersReducedMotion();
  const [bugs, setBugs] = React.useState<LiveBug[]>([]);
  const [squashed, setSquashed] = React.useState(0);
  const expiryTimers = React.useRef(new Map<number, ReturnType<typeof setTimeout>>());

  React.useEffect(() => {
    if (reducedMotion) return;

    const spawn = () => {
      setBugs((current) => {
        if (current.length >= MAX_LIVE_BUGS) return current;
        const id = nextBugId++;
        const timer = setTimeout(() => {
          expiryTimers.current.delete(id);
          setBugs((live) => live.filter((bug) => bug.id !== id));
        }, BUG_LIFETIME_MS);
        expiryTimers.current.set(id, timer);
        return [
          ...current,
          {
            id,
            xPct: 10 + Math.random() * 80,
            yPct: 18 + Math.random() * 64,
            emoji: BUG_EMOJI[Math.floor(Math.random() * BUG_EMOJI.length)],
          },
        ];
      });
    };

    const interval = setInterval(spawn, SPAWN_INTERVAL_MS);
    return () => {
      clearInterval(interval);
      expiryTimers.current.forEach(clearTimeout);
      expiryTimers.current.clear();
    };
  }, [reducedMotion]);

  const squash = (id: number) => {
    const timer = expiryTimers.current.get(id);
    if (timer) {
      clearTimeout(timer);
      expiryTimers.current.delete(id);
    }
    setBugs((current) => current.filter((bug) => bug.id !== id));
    setSquashed((count) => count + 1);
  };

  // A still field of bugs that never disperse is more distracting under
  // reduced motion than no game at all — skip it outright rather than
  // rendering a static, non-functional version.
  if (reducedMotion) return null;

  return (
    <div
      className={cn(
        "relative h-[150px] overflow-hidden rounded-card border-2 border-dashed border-rule-strong bg-ink-0",
        className,
      )}
    >
      <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex items-center justify-between px-s3 py-s2">
        <span className="font-data text-[10px] font-medium uppercase tracking-[0.14em] text-txt-lo">
          Nothing to do while the agents work? Squash some bugs.
        </span>
        <span className="rounded-chip bg-pop px-s2 py-[1px] font-data text-[11px] font-bold text-txt-inv">
          🐛 ×{squashed}
        </span>
      </div>

      {bugs.length === 0 && (
        <p className="absolute inset-0 flex items-center justify-center font-data text-[11px] uppercase tracking-[0.14em] text-txt-lo">
          incoming…
        </p>
      )}

      {bugs.map((bug) => (
        <button
          key={bug.id}
          type="button"
          onClick={() => squash(bug.id)}
          aria-label="Squash bug"
          className="evalon-bug-pop absolute flex h-9 w-9 items-center justify-center rounded-full text-[20px] leading-none transition-transform duration-fast ease-evalon hover:scale-125 active:scale-90"
          style={{ left: `${bug.xPct}%`, top: `${bug.yPct}%` }}
        >
          {bug.emoji}
        </button>
      ))}
    </div>
  );
}
