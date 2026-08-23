"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { useCountUp } from "@/hooks/useCountUp";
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
  const toneGlow = derivation === "ai" ? "var(--signal-glow)" : "var(--warn-wash)";

  return (
    <EvidencePopover label={label} score={clamped} evidence={evidence} derivation={derivation} onExpand={onExpand}>
      <div
        className={cn("evalon-stamp rounded-card border-2 border-rule bg-ink-50", CARD_PADDING[size])}
        style={{ "--stamp-color": toneGlow } as React.CSSProperties}
      >
        <div className="border-b-2 border-rule pb-s2">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
            {label}
          </span>
        </div>

        <div className={cn("font-display mt-s3 font-bold", SCORE_TEXT[size], toneText)}>{displayScore.toFixed(1)}</div>

        <div className={cn("relative mt-s2 w-full overflow-hidden rounded-full bg-rule", RULE_HEIGHT[size])}>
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
