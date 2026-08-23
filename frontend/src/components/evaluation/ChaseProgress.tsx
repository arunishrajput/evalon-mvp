"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { usePrefersReducedMotion } from "@/hooks/useReducedMotion";

export interface ChaseProgressProps {
  /** 0-100, monotonic — driven by real pipeline checkpoints, not a fake timer. */
  percent: number;
  /** True once the evaluation has reached any terminal state. */
  caught: boolean;
  className?: string;
}

const COP_APPEAR = 28; // % progress at which the officer enters, from behind
const MAX_POS = 90; // furthest left% either runner travels
const INITIAL_GAP = 22; // gap (in left%) once the officer first appears
const CLOSE_GAP = 8; // gap threshold for the "nervous glance / reaching arm" beat
const TACKLE_HOLD_MS = 550; // how long the tackle pose holds before settling into cuffed

const CAPTIONS: { upTo: number; text: string }[] = [
  { upTo: COP_APPEAR, text: "Thief's got a head start…" },
  { upTo: 65, text: "Officer spotted them — pursuit is on!" },
  { upTo: 99, text: "Closing in fast…" },
  { upTo: 100, text: "CAUGHT RED-HANDED. Case closed." },
];

type Phase = "running" | "tackle" | "cuffed";

interface Dust {
  id: number;
  left: number;
}

interface Impact {
  id: number;
  dx: number;
  dy: number;
  color: string;
}

interface Confetti {
  id: number;
  jitter: number;
  color: string;
  delay: number;
}

const IMPACT_COLORS = ["#ffd23f", "#ff4d6d", "#7cf5c4", "#f1eefb"];
const CONFETTI_COLORS = ["#ffd23f", "#ff4d6d", "#7cf5c4", "#4bb0ff", "#f1eefb"];

function clampPct(n: number): number {
  return Math.min(100, Math.max(0, n));
}

function captionFor(percent: number, caught: boolean): string {
  if (caught) return CAPTIONS[CAPTIONS.length - 1].text;
  return (CAPTIONS.find((c) => percent <= c.upTo) ?? CAPTIONS[CAPTIONS.length - 2]).text;
}

/**
 * The two pixel-art runners are plain SVG `<rect>` grids (crisp edges, no
 * raster assets) ported from the operator-supplied reference prototype
 * (`chase-progress-bar.html`) — same geometry, same choreography. Their
 * paint (hoodie/uniform/skin/siren/loot) is a bespoke small palette scoped
 * to this one illustration, the same precedent `PrintReport`'s `--pr-*`
 * tokens already set for a surface that isn't the app's own screen chrome:
 * a second documented palette for a second surface, not loose hex values.
 * `--text-hi` is reused for the two "highlight" rects since it happens to
 * already match. `.evalon-chase-rig` gets the run bob; `leg-back/-front`
 * and `arm-back/-front` get the opposing swing; all of it turns off via
 * `.evalon-chase-frozen` the instant the chase resolves.
 */
function ThiefSvg() {
  return (
    <svg viewBox="0 0 46 60">
      <g className="evalon-chase-rig">
        <g className="evalon-chase-leg-back">
          <rect x="19" y="38" width="6" height="16" fill="#1b1626" />
        </g>
        <g className="evalon-chase-leg-front">
          <rect x="21" y="38" width="6" height="16" fill="#0f0c15" />
        </g>
        <rect x="10" y="20" width="24" height="18" fill="#3a3352" />
        <rect x="10" y="24" width="24" height="3" fill="var(--text-hi)" opacity="0.35" />
        <rect x="10" y="30" width="24" height="3" fill="var(--text-hi)" opacity="0.35" />
        <rect x="2" y="24" width="8" height="10" fill="#c98a3a" />
        <rect x="2" y="24" width="8" height="2" fill="#8a5a1f" />
        <g className="evalon-chase-arm-back">
          <rect x="9" y="22" width="5" height="14" fill="#332c48" />
        </g>
        <g className="evalon-chase-arm-front">
          <rect x="30" y="22" width="5" height="14" fill="#241f36" />
        </g>
        <g className="evalon-chase-head">
          <rect x="13" y="6" width="18" height="14" fill="#e0a978" />
          <rect x="11" y="4" width="22" height="5" fill="#1b1626" />
          <rect x="11" y="10" width="22" height="4" fill="#1b1626" />
          <rect x="17" y="11" width="3" height="2" fill="var(--text-hi)" />
          <rect x="24" y="11" width="3" height="2" fill="var(--text-hi)" />
        </g>
      </g>
    </svg>
  );
}

function CopSvg() {
  return (
    <svg viewBox="0 0 46 60">
      <g className="evalon-chase-rig">
        <g className="evalon-chase-leg-back">
          <rect x="19" y="38" width="6" height="16" fill="#123256" />
        </g>
        <g className="evalon-chase-leg-front">
          <rect x="21" y="38" width="6" height="16" fill="#0c2440" />
        </g>
        <rect x="10" y="20" width="24" height="18" fill="#1c4c85" />
        <rect x="20" y="20" width="6" height="18" fill="#ffd23f" opacity="0.9" />
        <g className="evalon-chase-arm-back">
          <rect x="9" y="22" width="5" height="14" fill="#194575" />
        </g>
        <g className="evalon-chase-arm-front">
          <rect x="30" y="22" width="5" height="14" fill="#123256" />
        </g>
        <g className="evalon-chase-head">
          <rect x="13" y="8" width="18" height="12" fill="#e0a978" />
          <rect x="10" y="2" width="24" height="6" fill="#0a2242" />
          <rect x="10" y="6" width="24" height="3" fill="#081b35" />
          <rect x="20" y="1" width="6" height="3" className="evalon-chase-siren" />
          <rect x="17" y="13" width="3" height="2" fill="var(--text-hi)" />
          <rect x="24" y="13" width="3" height="2" fill="var(--text-hi)" />
        </g>
      </g>
    </svg>
  );
}

function CuffsIcon({ left }: { left: number }) {
  return (
    <svg className="evalon-chase-cuffs" style={{ left: `${left}%` }} viewBox="0 0 14 8">
      <circle cx="4" cy="4" r="3" fill="none" stroke="#c9c9d6" strokeWidth="2" />
      <circle cx="10" cy="4" r="3" fill="none" stroke="#c9c9d6" strokeWidth="2" />
      <rect x="6" y="3" width="2" height="2" fill="#c9c9d6" />
    </svg>
  );
}

/**
 * A pixel-art thief pursued by a police officer along the evaluation's real
 * progress — mounted by `ProgressStream` for the life of an active run.
 * `percent` comes from the same pipeline checkpoints the stage list already
 * tracks, so the chase reflects actual progress, not a timer. The officer
 * enters from behind once the chase clears `COP_APPEAR`, both runners glance
 * back / reach out once the gap tightens, and the instant `caught` flips
 * true they tackle, shake the stage, and settle into a cuffed pose with
 * confetti and a "CAUGHT!" banner. Pure decoration: `aria-hidden`, the real
 * state lives in the stage list this sits above.
 */
export function ChaseProgress({ percent, caught, className }: ChaseProgressProps) {
  const reducedMotion = usePrefersReducedMotion();
  const pct = clampPct(percent);
  const particleId = React.useRef(0);

  const [phase, setPhase] = React.useState<Phase>("running");
  const [dust, setDust] = React.useState<Dust[]>([]);
  const [impact, setImpact] = React.useState<Impact[]>([]);
  const [confetti, setConfetti] = React.useState<Confetti[]>([]);

  const thiefPos = phase === "running" ? (pct / 100) * MAX_POS : MAX_POS;
  const copVisible = pct >= COP_APPEAR || phase !== "running";
  const local = clampPct(((pct - COP_APPEAR) / (100 - COP_APPEAR)) * 100) / 100;
  const gap = INITIAL_GAP * (1 - local);
  const copPos = phase === "running" ? Math.max(0, thiefPos - gap) : MAX_POS;
  const close = phase === "running" && copVisible && gap < CLOSE_GAP;
  const speed = Math.max(0.15, 0.3 - (1 - Math.min(gap, INITIAL_GAP) / INITIAL_GAP) * 0.14);

  React.useEffect(() => {
    if (!caught) {
      setPhase("running");
      return;
    }
    setPhase("tackle");
    const timer = setTimeout(() => setPhase("cuffed"), TACKLE_HOLD_MS);
    return () => clearTimeout(timer);
  }, [caught]);

  // Dust kicks up behind both runners while the chase is live — pure
  // flourish, skipped under reduced motion rather than degraded in place.
  React.useEffect(() => {
    if (reducedMotion || phase !== "running" || pct <= 0 || pct >= 100) return;
    const interval = setInterval(() => {
      setDust((current) => {
        const next = [...current, { id: particleId.current++, left: thiefPos - 2 }];
        if (copVisible) next.push({ id: particleId.current++, left: copPos - 2 });
        return next.slice(-10);
      });
    }, 240);
    return () => clearInterval(interval);
  }, [reducedMotion, phase, pct, thiefPos, copPos, copVisible]);

  // Impact burst on the tackle, confetti once cuffed — same reduced-motion
  // skip as the dust; the tackle/cuffed poses themselves are plain CSS
  // classes, not particles, so they still render either way.
  React.useEffect(() => {
    if (phase === "tackle") {
      setDust([]);
      if (reducedMotion) return;
      setImpact(
        Array.from({ length: 6 }, (_, i) => {
          const angle = (i / 6) * Math.PI * 2;
          return { id: i, dx: Math.cos(angle) * 22, dy: Math.sin(angle) * 22, color: IMPACT_COLORS[i % IMPACT_COLORS.length] };
        }),
      );
      const timer = setTimeout(() => setImpact([]), 650);
      return () => clearTimeout(timer);
    }
    if (phase === "cuffed") {
      if (reducedMotion) return;
      setConfetti(
        Array.from({ length: 12 }, (_, i) => ({
          id: i,
          jitter: Math.random() * 16 - 8,
          color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
          delay: Math.random() * 0.2,
        })),
      );
      const timer = setTimeout(() => setConfetti([]), 1300);
      return () => clearTimeout(timer);
    }
    setImpact([]);
    setConfetti([]);
  }, [phase, reducedMotion]);

  return (
    <div
      aria-hidden="true"
      className={cn("rounded-card border-2 border-dashed border-rule-strong bg-ink-0 p-s3", className)}
    >
      <p className="mb-s2 text-center font-data text-[10px] font-medium uppercase tracking-[0.1em] text-txt-lo">
        {captionFor(pct, caught)}
      </p>

      <div className={cn("evalon-chase-stage relative h-[78px]", phase === "tackle" && "evalon-chase-shake")}>
        {dust.map((d) => (
          <span key={d.id} className="evalon-chase-dust" style={{ left: `${d.left}%` }} />
        ))}

        {copVisible && (
          <div
            className={cn(
              "evalon-chase-runner evalon-chase-cop",
              phase === "running" ? "evalon-chase-running" : "evalon-chase-frozen",
              phase === "tackle" && "evalon-chase-tackle",
              phase === "cuffed" && "evalon-chase-cuffed",
              close && "evalon-chase-close",
            )}
            style={{ left: `${copPos}%`, ["--chase-speed" as string]: `${speed}s` }}
          >
            <CopSvg />
          </div>
        )}

        <div
          className={cn(
            "evalon-chase-runner evalon-chase-thief",
            phase === "running" ? "evalon-chase-running" : "evalon-chase-frozen",
            phase === "tackle" && "evalon-chase-tackle",
            phase === "cuffed" && "evalon-chase-cuffed",
            close && "evalon-chase-close",
          )}
          style={{ left: `${thiefPos}%`, ["--chase-speed" as string]: `${speed}s` }}
        >
          <ThiefSvg />
        </div>

        {impact.map((spark) => (
          <span
            key={spark.id}
            className="evalon-chase-impact"
            style={{ left: `${thiefPos}%`, background: spark.color, ["--dx" as string]: `${spark.dx}px`, ["--dy" as string]: `${spark.dy}px` }}
          />
        ))}

        {phase === "cuffed" && <CuffsIcon left={thiefPos} />}

        {confetti.map((piece) => (
          <span
            key={piece.id}
            className="evalon-chase-confetti"
            style={{ left: `${thiefPos + piece.jitter}%`, background: piece.color, animationDelay: `${piece.delay}s` }}
          />
        ))}

        <p
          className={cn("evalon-chase-banner", phase === "cuffed" && "evalon-chase-banner-show")}
          style={{ left: `${thiefPos}%` }}
        >
          CAUGHT!
        </p>
      </div>

      <div className="mt-s2 h-[10px] overflow-hidden rounded-chip border-2 border-rule-strong bg-ink-50">
        <div className="evalon-chase-fill h-full" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
