import { cn } from "@/lib/utils";

export type ModelQueueState = "idle" | "loading" | "in_use" | "queued" | "unreachable";

export interface ModelQueueIndicatorProps {
  state: ModelQueueState;
  /** Used by the `in_use` default text: "EVALUATING · N QUEUED". */
  queuedCount?: number;
  /** Used by the `queued` default text: "QUEUED · ~NS". */
  etaSeconds?: number;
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

/**
 * Persistent, bottom-right, 220px. Makes the model-serialization architecture
 * visible to judges who would otherwise never see it — design system §5.
 */
export function ModelQueueIndicator({ state, queuedCount, etaSeconds, className }: ModelQueueIndicatorProps) {
  return (
    <div
      className={cn(
        "fixed bottom-s5 right-s5 z-40 flex w-[220px] items-center gap-s2 rounded-card border border-rule bg-ink-100 px-s3 py-s2",
        className,
      )}
    >
      <span className={cn("h-[6px] w-[6px] shrink-0 rounded-full", DOT_CLASS[state])} />
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
        {defaultText(state, queuedCount, etaSeconds)}
      </span>
    </div>
  );
}
