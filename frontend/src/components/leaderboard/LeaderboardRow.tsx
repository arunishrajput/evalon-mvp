"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { Verdict } from "@/components/evaluation/Verdict";

export interface LeaderboardRowProps {
  rank: number;
  repoName: string | null;
  participantName: string | null;
  score: number;
  /**
   * Present only when the viewer can legitimately see this submission's
   * evidence (an admin/owner viewing any row, or a participant viewing their
   * own) — `_require_evaluation_access` (backend/app/api/v1/evaluations.py)
   * denies everyone else. Renders a real evidence-backed `Verdict` when set;
   * otherwise a bare tabular score, never evidence synthesized to satisfy
   * `Verdict`'s required tuple.
   */
  verdict?: { evidence: [string, string]; derivation: "ai" | "fallback" };
  percentile: number | null;
  href?: string;
  isCurrentUser?: boolean;
  className?: string;
  /** Admin rankings only — the participant leaderboard omits these and gets no checkbox column. */
  selection?: { checked: boolean; onToggle: () => void; disabled?: boolean };
}

/** Mirrors `percentile_label` (backend/app/scoring/normalizer.py) — display formatting of an already-computed number, not a new calculation. */
function percentileLabel(percentile: number): string {
  return `Top ${Math.max(0, Math.round(100 - percentile))}%`;
}

/**
 * One ranked row — admin rankings table and participant leaderboard alike,
 * design system §5: rank fixed 48px, project name `h2`, score as compact
 * `Verdict`, percentile as a `label` chip. The current user's row gets a
 * `--signal-wash` background and a 2px `--signal` left border; otherwise
 * rows are separated by hairlines only, no zebra striping.
 */
export function LeaderboardRow({
  rank,
  repoName,
  participantName,
  score,
  verdict,
  percentile,
  href,
  isCurrentUser = false,
  className,
  selection,
}: LeaderboardRowProps) {
  const title = repoName ?? "Untitled repository";
  const isPodium = rank <= 3;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -1 }}
      transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
      className={cn(
        "flex items-center gap-s4 rounded-card border-2 border-transparent py-s3 pl-s3 pr-s4 transition-all duration-base ease-evalon hover:border-rule hover:bg-ink-50",
        isCurrentUser && "border-signal bg-signal-wash hover:bg-signal-wash",
        className,
      )}
    >
      {selection && (
        <input
          type="checkbox"
          checked={selection.checked}
          onChange={selection.onToggle}
          disabled={selection.disabled}
          aria-label={`Select ${title} for comparison`}
          className="h-4 w-4 shrink-0 accent-signal"
        />
      )}
      {/* Rank is ordinal position, not a confidence-legend color — the top-3
          medal sticker is purely decorative celebration, never applied to a score. */}
      {isPodium ? (
        <span
          className="evalon-sticker flex h-[40px] w-[48px] shrink-0 items-center justify-center rounded-chip bg-pop font-display text-[18px] font-bold text-txt-inv shadow-[2px_2px_0_0_var(--pop2-glow)]"
          aria-hidden="true"
        >
          {rank === 1 ? "🏆" : rank}
        </span>
      ) : (
        <span className="w-[48px] shrink-0 text-center font-data text-[20px] font-medium leading-none tracking-[-0.01em] text-txt-hi">
          {rank}
        </span>
      )}
      <div className="min-w-0 flex-1">
        {/* A `<Link>`, not a wrapper around the whole row — Verdict below is itself a `<button>` trigger, and a button can't nest inside an anchor. */}
        {href ? (
          <Link href={href} className="block truncate font-prose text-[18px] font-semibold leading-[1.4] text-txt-hi hover:underline">
            {title}
          </Link>
        ) : (
          <p className="truncate font-prose text-[18px] font-semibold leading-[1.4] text-txt-hi">{title}</p>
        )}
        {participantName && (
          <p className="truncate font-data text-[11px] uppercase tracking-[0.1em] text-txt-lo">{participantName}</p>
        )}
      </div>
      {percentile !== null && (
        <span className="shrink-0 rounded-chip border-2 border-rule-strong px-s3 py-s1 font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
          {percentileLabel(percentile)}
        </span>
      )}
      <div className="w-[160px] shrink-0">
        {verdict ? (
          <Verdict label={title} score={score} evidence={verdict.evidence} derivation={verdict.derivation} size="compact" />
        ) : (
          <span className="font-data text-[20px] font-medium tabular-nums leading-none tracking-[-0.01em] text-txt-hi">
            {score.toFixed(1)}
          </span>
        )}
      </div>
    </motion.div>
  );
}
