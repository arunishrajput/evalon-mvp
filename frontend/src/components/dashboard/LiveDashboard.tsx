"use client";

import * as React from "react";
import { motion, MotionConfig, type Variants } from "framer-motion";
import { StatCard } from "./StatCard";
import { ScoreHistogram } from "./ScoreHistogram";
import { TechStackBars } from "./TechStackBars";
import { Top5Preview } from "./Top5Preview";
import { ModelQueueIndicator, type ModelQueueState } from "@/components/degradation/ModelQueueIndicator";
import { EmptyState } from "@/components/degradation/EmptyState";
import { ReconnectingStrip } from "@/components/degradation/ReconnectingStrip";
import { useDashboardStream } from "@/hooks/useDashboardStream";
import { api } from "@/lib/api";
import type { Dashboard, ModelStatus } from "@/lib/types";

const MODEL_STATUS_POLL_MS = 4000;

function deriveQueueState(status: ModelStatus): ModelQueueState {
  if (!status.reachable) return "unreachable";
  if (!status.holder) return "idle";
  return status.loading ? "loading" : "in_use";
}

export interface LiveDashboardProps {
  hackathonId: string;
  /** Server-rendered-safe initial snapshot, shown until the stream's first `stats_update` arrives. */
  initialStats: Dashboard;
}

/**
 * The admin's live view of one hackathon — design system §5, PRD Epic D1.
 * Stats arrive over SSE (`useDashboardStream`); the model queue has no
 * channel of its own, so it's polled directly on an interval instead.
 */
type DeltaFields = Pick<
  Dashboard,
  "total_submissions" | "evaluations_completed" | "evaluations_in_progress" | "evaluations_queued" | "evaluations_failed"
>;

const statRow: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.06 } },
};

const statItem: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35, ease: [0.2, 0.8, 0.2, 1] } },
};

const ZERO_DELTAS: DeltaFields = {
  total_submissions: 0,
  evaluations_completed: 0,
  evaluations_in_progress: 0,
  evaluations_queued: 0,
  evaluations_failed: 0,
};

export function LiveDashboard({ hackathonId, initialStats }: LiveDashboardProps) {
  const { stats: liveStats, connection } = useDashboardStream(hackathonId);
  const stats = liveStats ?? initialStats;
  const [modelStatus, setModelStatus] = React.useState<ModelStatus | null>(null);

  // Computed only when a genuinely new `stats_update` lands (via the effect
  // below, keyed on the `stats` object reference) — never on every render,
  // so the model-status poll's own 4s re-renders don't wipe the delta out
  // before a human ever sees it.
  const [deltas, setDeltas] = React.useState<DeltaFields>(ZERO_DELTAS);
  const previousStatsRef = React.useRef<Dashboard>(initialStats);

  React.useEffect(() => {
    let cancelled = false;
    const poll = () => {
      api
        .get<ModelStatus>("/api/v1/admin/model/status")
        .then((data) => {
          if (!cancelled) setModelStatus(data);
        })
        .catch(() => undefined);
    };
    poll();
    const interval = setInterval(poll, MODEL_STATUS_POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  React.useEffect(() => {
    const previous = previousStatsRef.current;
    if (previous === stats) return;
    setDeltas({
      total_submissions: stats.total_submissions - previous.total_submissions,
      evaluations_completed: stats.evaluations_completed - previous.evaluations_completed,
      evaluations_in_progress: stats.evaluations_in_progress - previous.evaluations_in_progress,
      evaluations_queued: stats.evaluations_queued - previous.evaluations_queued,
      evaluations_failed: stats.evaluations_failed - previous.evaluations_failed,
    });
    previousStatsRef.current = stats;
  }, [stats]);

  return (
    <MotionConfig reducedMotion="user">
    <div className="flex flex-col gap-s6">
      {connection === "reconnecting" && <ReconnectingStrip className="rounded-card border border-warn-dim" />}

      <motion.div
        variants={statRow}
        initial="hidden"
        animate="show"
        className="grid grid-cols-2 gap-s4 sm:grid-cols-3 lg:grid-cols-5"
      >
        <motion.div variants={statItem}>
          <StatCard label="Submitted" value={stats.total_submissions} delta={deltas.total_submissions} />
        </motion.div>
        <motion.div variants={statItem}>
          <StatCard label="Completed" value={stats.evaluations_completed} delta={deltas.evaluations_completed} />
        </motion.div>
        <motion.div variants={statItem}>
          <StatCard label="In progress" value={stats.evaluations_in_progress} delta={deltas.evaluations_in_progress} />
        </motion.div>
        <motion.div variants={statItem}>
          <StatCard label="Queued" value={stats.evaluations_queued} delta={deltas.evaluations_queued} />
        </motion.div>
        <motion.div variants={statItem}>
          <StatCard label="Failed" value={stats.evaluations_failed} delta={deltas.evaluations_failed} />
        </motion.div>
      </motion.div>

      <div className="grid gap-s5 lg:grid-cols-2">
        <div className="rounded-card border border-rule bg-ink-50 p-s4 transition-colors duration-fast ease-evalon hover:border-rule-strong">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
            <span aria-hidden="true" className="mr-s2 inline-block h-[6px] w-[6px] rounded-full bg-aurora align-middle" />
            Score distribution
          </span>
          <div className="mt-s3">
            <ScoreHistogram scoreDistribution={stats.score_distribution} />
          </div>
        </div>

        <div className="rounded-card border border-rule bg-ink-50 p-s4 transition-colors duration-fast ease-evalon hover:border-rule-strong">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
            <span aria-hidden="true" className="mr-s2 inline-block h-[6px] w-[6px] rounded-full bg-aurora align-middle" />
            Tech stack frequency
          </span>
          <div className="mt-s3">
            <TechStackBars techStackFrequency={stats.tech_stack_frequency} />
          </div>
        </div>
      </div>

      <div className="grid gap-s5 lg:grid-cols-2">
        <div className="rounded-card border border-rule bg-ink-50 p-s4 transition-colors duration-fast ease-evalon hover:border-rule-strong">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
            <span aria-hidden="true" className="mr-s2 inline-block h-[6px] w-[6px] rounded-full bg-aurora align-middle" />
            Top 5
          </span>
          <div className="mt-s3">
            <Top5Preview entries={stats.top5_preview} />
          </div>
        </div>

        {modelStatus ? (
          <ModelQueueIndicator
            state={deriveQueueState(modelStatus)}
            queuedCount={modelStatus.queue_depth}
            expanded={{
              currentModel: modelStatus.current,
              holder: modelStatus.holder,
              queueDepth: modelStatus.queue_depth,
              etaSeconds: modelStatus.eta_seconds,
            }}
          />
        ) : (
          <EmptyState title="Model status unavailable" message="Couldn't reach the model queue endpoint." tone="warn" />
        )}
      </div>
    </div>
    </MotionConfig>
  );
}
