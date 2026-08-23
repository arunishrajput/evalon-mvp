"use client";

import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

export type ModelQueueState = "idle" | "loading" | "in_use" | "queued" | "unreachable";

export interface ModelQueueIndicatorProps {
  state: ModelQueueState;
  /** Used by the `in_use` default text: "EVALUATING · N QUEUED". */
  queuedCount?: number;
  /** Used by the `queued` default text: "QUEUED · ~NS". */
  etaSeconds?: number;
  /** Overrides the default per-state text — for callers outside the admin dashboard (e.g. the mentor composer), whose "in_use"/"queued" mean something other than "an evaluation is running". */
  label?: string;
  /**
   * Renders inline (not fixed bottom-right) with current model, lock holder,
   * queue depth, and estimated wait laid out as label/value rows — the
   * dashboard's "bottom right" region, design system §5, so judges can see
   * the resource-serialization architecture actually working.
   */
  expanded?: { currentModel: string | null; holder: string | null; queueDepth: number; etaSeconds: number };
  className?: string;
}

const DOT_CLASS: Record<ModelQueueState, string> = {
  idle: "bg-txt-lo",
  loading: "bg-signal animate-pulse",
  in_use: "bg-signal",
  queued: "bg-warn animate-pulse",
  unreachable: "bg-fail",
};

function defaultText(state: ModelQueueState, queuedCount?: number, etaSeconds?: number): string {
  switch (state) {
    case "idle":
      return "MODEL IDLE";
    case "loading":
      return "LOADING QWEN2.5-CODER";
    case "in_use":
      return queuedCount ? `EVALUATING · ${queuedCount} QUEUED` : "EVALUATING";
    case "queued":
      return etaSeconds ? `QUEUED · ~${etaSeconds}S` : "QUEUED";
    case "unreachable":
      return "MODEL HOST UNREACHABLE";
  }
}

const LABEL_CLASS = "font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo";
const VALUE_CLASS = "font-data text-[13px] text-txt-hi";

/**
 * Persistent, bottom-right, 220px by default. Makes the model-serialization
 * architecture visible to judges who would otherwise never see it — design
 * system §5. Pass `expanded` to render inline instead, with every field the
 * dashboard's queue region calls for.
 */
export function ModelQueueIndicator({ state, queuedCount, etaSeconds, label, expanded, className }: ModelQueueIndicatorProps) {
  const text = label ?? defaultText(state, queuedCount, etaSeconds);

  if (expanded) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
        className={cn("rounded-card border-2 border-rule bg-ink-50 p-s4", className)}
      >
        <div className="flex items-center gap-s2">
          <span className={cn("h-[8px] w-[8px] shrink-0 rounded-full", DOT_CLASS[state])} />
          <span className={LABEL_CLASS}>{text}</span>
        </div>
        <dl className="mt-s3 flex flex-col gap-s2 border-t-2 border-rule pt-s3">
          <div className="flex items-center justify-between gap-s3">
            <dt className={LABEL_CLASS}>Current model</dt>
            <dd className={cn(VALUE_CLASS, "truncate")}>{expanded.currentModel ?? "None loaded"}</dd>
          </div>
          <div className="flex items-center justify-between gap-s3">
            <dt className={LABEL_CLASS}>Lock holder</dt>
            <dd className={cn(VALUE_CLASS, "truncate")}>{expanded.holder ?? "None"}</dd>
          </div>
          <div className="flex items-center justify-between gap-s3">
            <dt className={LABEL_CLASS}>Queue depth</dt>
            <dd className={cn(VALUE_CLASS, "tabular-nums")}>{expanded.queueDepth}</dd>
          </div>
          <div className="flex items-center justify-between gap-s3">
            <dt className={LABEL_CLASS}>Est. wait</dt>
            <dd className={cn(VALUE_CLASS, "tabular-nums")}>{expanded.etaSeconds.toFixed(0)}s</dd>
          </div>
        </dl>
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, x: 8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
      className={cn(
        "fixed bottom-s5 right-s5 z-40 flex w-[220px] items-center gap-s2 rounded-card border-2 border-rule bg-ink-100 px-s3 py-s2 shadow-[3px_3px_0_0_var(--violet-glow)]",
        className,
      )}
    >
      <span className={cn("h-[8px] w-[8px] shrink-0 rounded-full", DOT_CLASS[state])} />
      <span className={cn(LABEL_CLASS, "text-txt-mid")}>{text}</span>
    </motion.div>
  );
}
