"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { Verdict } from "@/components/evaluation/Verdict";

export interface LeaderboardRowProps {
  rank: number;
  teamName: string | null;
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
 * Medal metadata for the top 3 ranks — gold/silver/bronze, per §"Podium" in
 * globals.css. Full literal class strings (not built from a template) so
 * Tailwind's JIT scanner can see and generate them.
 */
const PODIUM: Record<number, { emoji: string; label: string; badge: string; row: string }> = {
  1: {
    emoji: "🥇",
    label: "1st",
    badge: "border-gold bg-gold-wash text-gold shadow-[2px_2px_0_0_var(--gold-glow)]",
    row: "border-gold bg-gold-wash hover:bg-gold-wash",
  },
  2: {
    emoji: "🥈",
    label: "2nd",
    badge: "border-silver bg-silver-wash text-silver shadow-[2px_2px_0_0_var(--silver-glow)]",
    row: "border-silver bg-silver-wash hover:bg-silver-wash",
  },
  3: {
    emoji: "🥉",
    label: "3rd",
    badge: "border-bronze bg-bronze-wash text-bronze shadow-[2px_2px_0_0_var(--bronze-glow)]",
    row: "border-bronze bg-bronze-wash hover:bg-bronze-wash",
  },
};

/**
 * One ranked row — admin rankings table and participant leaderboard alike,
 * design system §5: rank fixed 52px, project name `h2`, score as compact
 * `Verdict`, percentile as a `label` chip. The current user's row gets a
 * `--signal-wash` background and a 2px `--signal` left border (takes
 * priority over the podium tint below it); otherwise a top-3 row gets a
 * gold/silver/bronze wash and border, and remaining rows are separated by
 * hairlines only, no zebra striping.
 */
export function LeaderboardRow({
  rank,
  teamName,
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
  const title = teamName ?? repoName ?? "Untitled repository";
  const podium = PODIUM[rank];

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -1 }}
      transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
      className={cn(
        "flex items-center gap-s4 rounded-card border-2 border-transparent py-s3 pl-s3 pr-s4 transition-all duration-base ease-evalon hover:border-rule hover:bg-ink-50",
        !isCurrentUser && podium && podium.row,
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
          medal badge is purely decorative celebration, never applied to a score. */}
      {podium ? (
        <span
          className={cn(
            "evalon-sticker flex h-[44px] w-[52px] shrink-0 flex-col items-center justify-center gap-[1px] rounded-chip border-2 font-display leading-none",
            podium.badge,
          )}
          aria-hidden="true"
        >
          <span className="text-[18px] leading-none">{podium.emoji}</span>
          <span className="font-data text-[10px] font-bold uppercase leading-none tracking-[0.08em]">
            {podium.label}
          </span>
        </span>
      ) : (
        <span className="w-[52px] shrink-0 text-center font-data text-[20px] font-medium leading-none tracking-[-0.01em] text-txt-hi">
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
