import { EmptyState } from "@/components/degradation/EmptyState";
import type { ComparativeResult } from "@/lib/types";

export interface CompareCardProps {
  comparative: ComparativeResult | null;
}

const MIN_POOL_FOR_COMPARISON = 3;

/**
 * "How You Compare" — rank, percentile, delta vs pool average, tech-stack
 * diff. Below three evaluated submissions, a neutral graphite card explains
 * why instead of showing zeros or an empty chart — design system §5/§6.
 */
export function CompareCard({ comparative }: CompareCardProps) {
  if (!comparative || !comparative.sufficient_data) {
    const soFar = comparative?.total_submissions_in_pool ?? 0;
    return (
      <EmptyState
        title="Comparison pending"
        message={`Comparison unlocks once ${MIN_POOL_FOR_COMPARISON} teams have been evaluated. ${soFar} so far.`}
      />
    );
  }

  return (
    <div className="rounded-card border border-rule bg-ink-50 p-s5">
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
        How you compare
      </span>
      <div className="mt-s3 flex flex-wrap items-baseline gap-s3 font-data text-[20px] font-medium leading-none tracking-[-0.01em] text-txt-hi">
        <span>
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
