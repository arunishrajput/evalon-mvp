import Link from "next/link";
import { EmptyState } from "@/components/degradation/EmptyState";
import { cn } from "@/lib/utils";
import type { Top5PreviewEntry } from "@/lib/types";

export interface Top5PreviewProps {
  entries: Top5PreviewEntry[];
}

/**
 * Live top-5 preview. A bare tabular score, not a `Verdict` — this is a
 * frequently-refreshing summary list, not a scored criterion, and fetching
 * each entry's full evidence on every `stats_update` would turn a light
 * SSE-driven preview into a per-refresh fan-out of report requests.
 */
export function Top5Preview({ entries }: Top5PreviewProps) {
  if (entries.length === 0) {
    return <EmptyState title="No completed evaluations yet" message="The top 5 fills in as submissions finish." />;
  }

  return (
    <ol className="flex flex-col gap-s1">
      {entries.map((entry) => (
        <li key={entry.submission_id}>
          <Link
            href={`/participant/evaluation/${entry.submission_id}`}
            className="flex items-center gap-s3 rounded-chip px-s3 py-s2 transition-all duration-fast ease-evalon hover:translate-x-[2px] hover:bg-ink-100"
          >
            <span
              className={cn(
                "flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-chip font-data text-[11px] font-bold tabular-nums",
                entry.rank <= 3 ? "bg-pop text-txt-inv" : "text-txt-lo",
              )}
            >
              {entry.rank}
            </span>
            <span className="min-w-0 flex-1 truncate font-prose text-[13px] text-txt-hi">
              {entry.team_name ?? entry.repo_name ?? "Untitled repository"}
            </span>
            <span className="shrink-0 font-data text-[11px] uppercase tracking-[0.08em] text-txt-lo">
              {entry.participant_name}
            </span>
            <span className="shrink-0 font-data text-[15px] font-medium tabular-nums text-signal">
              {entry.final_score.toFixed(1)}
            </span>
          </Link>
        </li>
      ))}
    </ol>
  );
}
