"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { useEvaluationStream } from "@/hooks/useEvaluationStream";
import { EmptyState } from "@/components/degradation/EmptyState";
import { ReconnectingStrip } from "@/components/degradation/ReconnectingStrip";
import { BugSquashGame } from "./BugSquashGame";
import { ChaseProgress } from "./ChaseProgress";
import type { AgentCompleteEventData, ProgressEventData, TerminalEventData, TerminalEventType } from "@/lib/types";

export interface ProgressStreamProps {
  submissionId: string;
  className?: string;
  /** Fires once when a terminal event lands — the cue to fetch the full report. */
  onTerminal?: (terminal: { type: TerminalEventType; data: TerminalEventData }) => void;
}

type RowVisualStatus = "pending" | "active" | "waiting" | "done" | "failed";

interface StreamRow {
  id: string;
  label: string;
  status: RowVisualStatus;
  elapsedMs: number | null;
}

const WAITING_LABEL = "Waiting for model — you're next in queue";

const ROW_DEFS = [
  { id: "clone", label: "Clone repository" },
  { id: "analyze_structure", label: "Analyse file structure" },
  { id: "static_analysis", label: "Static analysis" },
  { id: "repo_understanding", label: "Repository understanding" },
  { id: "code_quality", label: "Code quality" },
  { id: "innovation", label: "Innovation" },
] as const;

const AGENT_ROW_INDEX = { repo_understanding: 3, code_quality: 4, innovation: 5 } as const;

function firstAtOrAbove(events: ProgressEventData[], pct: number): ProgressEventData | undefined {
  return events.find((event) => event.progress_pct >= pct);
}

function agentEventFor(events: AgentCompleteEventData[], agentId: string): AgentCompleteEventData | undefined {
  return events.find((event) => event.agent_id === agentId);
}

function elapsedMs(fromIso: string | null, toIso: string | null): number | null {
  if (!fromIso || !toIso) return null;
  return new Date(toIso).getTime() - new Date(fromIso).getTime();
}

function formatSeconds(ms: number): string {
  return `${(ms / 1000).toFixed(1)}s`;
}

function formatDuration(ms: number): string {
  const totalSeconds = Math.round(ms / 1000);
  if (totalSeconds < 60) return `${totalSeconds}s`;
  return `${Math.floor(totalSeconds / 60)}m ${totalSeconds % 60}s`;
}

/**
 * Derives the six canonical stage rows from the real event contract Phases
 * 5/6/8/9 actually emit (`cloning` -> `analyzing`@5-50% -> `evaluating`@55%
 * -> three `agent_complete` events -> terminal). This is narrower than
 * 02-ARCHITECTURE.md §6.1's full theoretical stage-key catalog — keys like
 * `aggregating`/`generating_report`/`embedding`/per-agent progress stages
 * are never published by the shipped pipeline, so rows built against them
 * would sit "pending" forever. The six rows below match the design
 * system §5 worked example exactly.
 */
function deriveRows(progressEvents: ProgressEventData[], agentEvents: AgentCompleteEventData[]): StreamRow[] {
  const checkpoints: (string | null)[] = [
    progressEvents[0]?.timestamp ?? null,
    firstAtOrAbove(progressEvents, 15)?.timestamp ?? null,
    firstAtOrAbove(progressEvents, 38)?.timestamp ?? null,
    firstAtOrAbove(progressEvents, 55)?.timestamp ?? null,
    agentEventFor(agentEvents, "repo_understanding")?.timestamp ?? null,
    agentEventFor(agentEvents, "code_quality")?.timestamp ?? null,
    agentEventFor(agentEvents, "innovation")?.timestamp ?? null,
  ];

  let doneCount = 0;
  while (doneCount < 6 && checkpoints[doneCount + 1] !== null) doneCount++;

  const modelWaiting = progressEvents.some((event) => event.stage === "model_waiting");

  return ROW_DEFS.map((def, index) => {
    const done = index < doneCount;
    const active = index === doneCount;
    const waiting = active && index === AGENT_ROW_INDEX.repo_understanding && modelWaiting;
    return {
      id: def.id,
      label: waiting ? WAITING_LABEL : def.label,
      status: done ? "done" : waiting ? "waiting" : active ? "active" : "pending",
      elapsedMs: done ? elapsedMs(checkpoints[index], checkpoints[index + 1]) : null,
    };
  });
}

const AGENT_MILESTONE_PCT = [70, 85, 97] as const;
/** How long the caught pose holds before the stream auto-collapses to its one-line summary. */
const CATCH_HOLD_MS = 1800;

/**
 * A 0-100 read on real progress for `ChaseProgress` — the same checkpoints
 * `deriveRows` uses, just collapsed to a single number instead of six rows.
 * The 5-55% range comes straight off the server's own `progress_pct`;
 * agent completions don't carry a percentage, so each one steps the chase
 * to a fixed milestone instead.
 */
function deriveOverallPercent(
  progressEvents: ProgressEventData[],
  agentEvents: AgentCompleteEventData[],
  terminal: boolean,
): number {
  if (terminal) return 100;
  const latestPct = progressEvents.length ? progressEvents[progressEvents.length - 1].progress_pct : 0;
  const agentPct = agentEvents.length > 0 ? AGENT_MILESTONE_PCT[Math.min(agentEvents.length, 3) - 1] : 0;
  return Math.max(latestPct, agentPct);
}

const MARKER_CLASS: Record<RowVisualStatus, string> = {
  done: "text-ok",
  active: "text-signal",
  waiting: "text-warn",
  failed: "text-fail",
  pending: "text-txt-lo",
};

const ROW_TONE_CLASS: Record<RowVisualStatus, string> = {
  done: "",
  active: "border-l-2 border-signal bg-signal-wash",
  waiting: "border-l-2 border-warn bg-warn-wash",
  failed: "border-l-2 border-fail bg-fail-wash",
  pending: "",
};

const LABEL_CLASS: Record<RowVisualStatus, string> = {
  done: "text-txt-mid",
  active: "text-txt-hi",
  waiting: "text-warn",
  failed: "text-fail",
  pending: "text-txt-lo",
};

function StageMarker({ status }: { status: RowVisualStatus }) {
  if (status === "done") return <span className={MARKER_CLASS.done}>✓</span>;
  if (status === "active" || status === "waiting" || status === "failed") {
    return (
      <span
        className={cn(
          "inline-block h-[6px] w-[6px] rounded-full",
          status === "active" && "animate-pulse bg-signal",
          status === "waiting" && "animate-pulse bg-warn",
          status === "failed" && "bg-fail",
        )}
      />
    );
  }
  return <span className="text-txt-lo">·</span>;
}

function StageRow({ row, index }: { row: StreamRow; index: number }) {
  return (
    <li
      className={cn(
        "evalon-stage-commit flex items-center gap-s3 rounded-card px-s3 py-s2",
        ROW_TONE_CLASS[row.status],
      )}
      style={row.status === "done" ? { animationDelay: `${index * 60}ms` } : undefined}
    >
      <span className="font-data w-[20px] shrink-0 text-[11px] text-txt-lo">{String(index + 1).padStart(2, "0")}</span>
      <span className="flex w-[16px] shrink-0 justify-center">
        <StageMarker status={row.status} />
      </span>
      <span className={cn("font-data flex-1 text-[13px] font-medium uppercase tracking-[0.1em]", LABEL_CLASS[row.status])}>
        {row.label}
      </span>
      <span className="font-data shrink-0 text-[12px] text-txt-lo">
        {row.status === "done" && row.elapsedMs !== null
          ? formatSeconds(row.elapsedMs)
          : row.status === "active"
            ? "running"
            : ""}
      </span>
    </li>
  );
}

/**
 * The only place numbered markers are allowed (design system §5) — the
 * pipeline is genuinely an ordered sequence. Collapses to a one-line summary
 * behind a disclosure caret once a terminal event lands.
 */
export function ProgressStream({ submissionId, className, onTerminal }: ProgressStreamProps) {
  const stream = useEvaluationStream(submissionId);
  const [expanded, setExpanded] = React.useState(true);
  const collapsedOnce = React.useRef(false);
  const notifiedOnce = React.useRef(false);

  React.useEffect(() => {
    if (stream.terminal && !notifiedOnce.current) {
      notifiedOnce.current = true;
      onTerminal?.(stream.terminal);
    }
  }, [stream.terminal, onTerminal]);

  const rows = React.useMemo(
    () => deriveRows(stream.progressEvents, stream.agentEvents),
    [stream.progressEvents, stream.agentEvents],
  );

  const overallPercent = React.useMemo(
    () => deriveOverallPercent(stream.progressEvents, stream.agentEvents, stream.terminal !== null),
    [stream.progressEvents, stream.agentEvents, stream.terminal],
  );

  const hardFailure = stream.terminal?.type === "failed" || (stream.error !== null && stream.error.recoverable === false);

  React.useEffect(() => {
    if (!stream.terminal || hardFailure || collapsedOnce.current) return;
    collapsedOnce.current = true;
    // Hold the collapse until the caught animation has actually played —
    // an instant collapse would hide the payoff `ChaseProgress` exists for.
    const timer = setTimeout(() => setExpanded(false), CATCH_HOLD_MS);
    return () => clearTimeout(timer);
  }, [stream.terminal, hardFailure]);

  if (hardFailure) {
    return (
      <div role="status" aria-live="assertive" className={className}>
        <EmptyState
          title="Evaluation failed"
          message={stream.error?.message ?? stream.terminal?.data.message ?? "Full evaluation couldn't complete. An organizer can retry."}
          tone="fail"
        />
      </div>
    );
  }

  const startedAt = stream.progressEvents[0]?.timestamp ?? null;
  const totalMs = stream.terminal ? elapsedMs(startedAt, stream.terminal.data.timestamp) : null;
  const degradedCount = stream.agentEvents.filter((event) => event.abstained).length;

  return (
    <div
      role="status"
      aria-live={stream.terminal ? "assertive" : "polite"}
      className={cn("rounded-card border-2 border-rule bg-ink-50", className)}
    >
      {stream.connection === "reconnecting" && <ReconnectingStrip />}

      {stream.terminal && !expanded ? (
        <button
          type="button"
          onClick={() => setExpanded(true)}
          className="flex w-full items-center justify-between rounded-card px-s4 py-s3 text-left transition-colors duration-fast ease-evalon hover:bg-ink-100"
          aria-expanded={false}
        >
          <span className="font-data text-[12px] font-medium uppercase tracking-[0.1em] text-txt-mid">
            {totalMs !== null ? `Evaluated in ${formatDuration(totalMs)}` : "Evaluated"} · {ROW_DEFS.length} stages ·{" "}
            {degradedCount} degraded
          </span>
          <span className="text-txt-lo" aria-hidden="true">
            ▾
          </span>
        </button>
      ) : (
        <div className="p-s3">
          <ChaseProgress percent={overallPercent} caught={stream.terminal !== null} className="mb-s3" />
          <ul className="flex flex-col gap-s1">
            {rows.map((row, index) => (
              <StageRow key={row.id} row={row} index={index} />
            ))}
          </ul>
          {!stream.terminal && <BugSquashGame className="mt-s3" />}
          {stream.terminal && (
            <button
              type="button"
              onClick={() => setExpanded(false)}
              className="mt-s2 flex items-center gap-s1 px-s3 font-data text-[11px] uppercase tracking-[0.1em] text-txt-lo transition-colors duration-fast ease-evalon hover:text-txt-mid"
              aria-expanded={true}
            >
              <span aria-hidden="true">▴</span> Collapse
            </button>
          )}
        </div>
      )}
    </div>
  );
}
