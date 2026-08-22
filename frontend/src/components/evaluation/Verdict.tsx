"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { EvidencePopover } from "./EvidencePopover";

export interface VerdictProps {
  label: string;
  score: number;
  /** Tuple, by design — the type system makes an evidence-free score impossible to render. */
  evidence: [string, string];
  derivation: "ai" | "fallback";
  size?: "hero" | "default" | "compact";
  onExpand?: () => void;
}

type Size = NonNullable<VerdictProps["size"]>;

const RULE_HEIGHT: Record<Size, string> = {
  hero: "h-[3px]",
  default: "h-[2px]",
  compact: "h-[1px]",
};

const SCORE_TEXT: Record<Size, string> = {
  hero: "text-[72px] leading-[0.9] tracking-[-0.03em]",
  default: "text-[40px] leading-none tracking-[-0.02em]",
  compact: "text-[20px] leading-none tracking-[-0.01em]",
};

const CARD_PADDING: Record<Size, string> = {
  hero: "p-s6",
  default: "p-s4",
  compact: "p-s3",
};

const COUNT_UP_MS = 900;

/** Counts 0 → target on mount; renders the final value instantly under reduced motion. */
function useCountUp(target: number, durationMs: number): number {
  const [value, setValue] = React.useState(target);

  React.useEffect(() => {
    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReducedMotion) {
      setValue(target);
      return;
    }
    setValue(0);
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min((now - start) / durationMs, 1);
      const eased = 1 - (1 - progress) ** 3;
      setValue(target * eased);
      if (progress < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, durationMs]);

  return value;
}

/**
 * The product's signature component (design system §4). A score is never
 * rendered without the two findings that drove it — `evidence` is a required
 * 2-tuple so that pairing is enforced by the type system, not convention. If
 * the API ever returns fewer than two items, fix the aggregator; never relax
 * this prop to `string[]`.
 */
export function Verdict({ label, score, evidence, derivation, size = "default", onExpand }: VerdictProps) {
  const clamped = Math.min(100, Math.max(0, score));
  const displayScore = useCountUp(clamped, COUNT_UP_MS);
  const toneText = derivation === "ai" ? "text-signal" : "text-warn";
  const toneBg = derivation === "ai" ? "bg-signal" : "bg-warn";

  return (
    <EvidencePopover label={label} score={clamped} evidence={evidence} derivation={derivation} onExpand={onExpand}>
      <div className={cn("rounded-card border border-rule bg-ink-50", CARD_PADDING[size])}>
        <div className="border-b border-rule pb-s2">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
            {label}
          </span>
        </div>

        <div className={cn("font-data mt-s3 font-medium", SCORE_TEXT[size], toneText)}>{displayScore.toFixed(1)}</div>

        <div className={cn("relative mt-s2 w-full overflow-hidden bg-rule", RULE_HEIGHT[size])}>
          <div
            className={cn("evalon-verdict-rule-fill absolute inset-y-0 left-0", toneBg)}
            style={{ width: `${clamped}%` }}
          />
        </div>

        {size !== "compact" && (
          <ul className="mt-s3 space-y-s1">
            {evidence.map((item) => (
              <li
                key={item}
                title={item}
                className={cn(
                  "line-clamp-2",
                  size === "hero"
                    ? "font-prose text-[13px] leading-[1.55] text-txt-mid"
                    : "font-data text-[13px] leading-[1.4] text-txt-mid",
                )}
              >
                · {item}
              </li>
            ))}
          </ul>
        )}
      </div>
    </EvidencePopover>
  );
}
