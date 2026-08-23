"use client";

import * as React from "react";
import { usePrefersReducedMotion } from "@/hooks/useReducedMotion";

interface Piece {
  id: number;
  left: number;
  color: string;
  delay: number;
  duration: number;
  drift: number;
  width: number;
  height: number;
}

const PIECE_COUNT = 70;
const BURST_MS = 3800;

// Podium medal colors plus the app's own pop/signal/violet accents — the
// same "bespoke small palette for a decorative surface" precedent already
// documented on ChaseProgress's confetti.
const CONFETTI_COLORS = [
  "var(--gold)",
  "var(--silver)",
  "var(--bronze)",
  "var(--pop)",
  "var(--pop2)",
  "var(--signal)",
  "var(--violet-400)",
  "var(--cyan)",
];

/**
 * One-shot celebratory burst fired the moment the leaderboard page mounts —
 * plain CSS pieces, no canvas-confetti dependency, mirroring the hand-rolled
 * approach `ChaseProgress` already uses for its cuffed-state confetti.
 * `fired` guards against a second burst if `prefers-reduced-motion` flips
 * after mount; reduced motion itself skips the burst entirely rather than
 * degrading it in place, same precedent as `ChaseProgress`.
 */
export function LeaderboardConfetti() {
  const reducedMotion = usePrefersReducedMotion();
  const fired = React.useRef(false);
  const [pieces, setPieces] = React.useState<Piece[]>([]);

  React.useEffect(() => {
    if (reducedMotion || fired.current) return;
    fired.current = true;
    setPieces(
      Array.from({ length: PIECE_COUNT }, (_, i) => ({
        id: i,
        left: Math.random() * 100,
        color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
        delay: Math.random() * 0.5,
        duration: 2.2 + Math.random() * 1.4,
        drift: Math.random() * 120 - 60,
        width: 5 + Math.random() * 5,
        height: 8 + Math.random() * 8,
      })),
    );
    const timer = setTimeout(() => setPieces([]), BURST_MS);
    return () => clearTimeout(timer);
  }, [reducedMotion]);

  if (pieces.length === 0) return null;

  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-[100] overflow-hidden">
      {pieces.map((p) => (
        <span
          key={p.id}
          className="evalon-leaderboard-confetti"
          style={{
            left: `${p.left}%`,
            width: `${p.width}px`,
            height: `${p.height}px`,
            background: p.color,
            animationDelay: `${p.delay}s`,
            animationDuration: `${p.duration}s`,
            ["--drift" as string]: `${p.drift}px`,
          }}
        />
      ))}
    </div>
  );
}
