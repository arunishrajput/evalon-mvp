import type * as React from "react";
import { EmptyState } from "@/components/degradation/EmptyState";
import type { ComparativeResult } from "@/lib/types";

export interface CompareCardProps {
  comparative: ComparativeResult | null;
}

/**
 * "How You Compare" — rank, percentile, delta vs pool average, tech-stack
 * diff. Every completed submission gets this, even a solo one (it's simply
 * "#1 / 1" until peers join and `recompute_pool` refreshes it — see
 * `app/agents/comparative.py`). A neutral graphite card only appears when
 * `comparative` itself is null, e.g. the agent failed for this evaluation —
 * design system §5/§6.
 */
export function CompareCard({ comparative }: CompareCardProps) {
  if (!comparative) {
    return (
      <EmptyState
        title="Comparison unavailable"
        message="Comparative analysis couldn't be generated for this evaluation."
      />
    );
  }

  return (
    <div className="evalon-stamp rounded-card border-2 border-rule bg-ink-50 p-s5" style={{ "--stamp-color": "var(--pop2-glow)" } as React.CSSProperties}>
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
        <span aria-hidden="true" className="mr-s2 inline-block h-[6px] w-[6px] rounded-full bg-aurora align-middle" />
        How you compare
      </span>
      <div className="mt-s3 flex flex-wrap items-baseline gap-s3 font-display text-[22px] font-bold leading-none tracking-[-0.01em] text-txt-hi">
        <span className="rounded-chip bg-pop px-s3 py-s1 text-txt-inv">
          #{comparative.rank_in_pool} / {comparative.total_submissions_in_pool}
        </span>
        <span className="text-txt-lo">·</span>
        <span className="text-signal">{comparative.percentile_label}</span>
        <span className="text-txt-lo">·</span>
        <span className={comparative.this_submission_score >= comparative.pool_average_score ? "text-ok" : "text-warn"}>
          {comparative.score_vs_average}
        </span>
      </div>

      {(comparative.shared_tech_stacks.length > 0 || comparative.unique_tech_stacks.length > 0) && (
        <ul className="mt-s4 flex flex-col gap-s1 border-t border-rule pt-s4">
          {comparative.unique_tech_stacks.map((entry) => (
            <li key={entry.tech} className="font-prose text-[13px] leading-[1.55] text-signal">
              {entry.message}
            </li>
          ))}
          {comparative.shared_tech_stacks.map((entry) => (
            <li key={entry.tech} className="font-prose text-[13px] leading-[1.55] text-txt-mid">
              {entry.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
