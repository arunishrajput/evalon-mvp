import type { ReactNode } from "react";
import type { ComparativeResult, Evaluation, ReportAgentResult, Submission } from "@/lib/types";

export interface PrintReportProps {
  submission: Submission;
  evaluation: Evaluation;
  submittedByName: string | null;
  agentLabel: (agentId: string) => string;
}

type Tone = "ok" | "warn" | "fail";

const PRIORITY_ORDER: Record<"high" | "medium" | "low", number> = { high: 0, medium: 1, low: 2 };
const PRIORITY_LABEL: Record<"high" | "medium" | "low", string> = { high: "High priority", medium: "Medium priority", low: "Low priority" };
const PRIORITY_TONE: Record<"high" | "medium" | "low", Tone> = { high: "fail", medium: "warn", low: "ok" };

const TONE_TEXT: Record<Tone, string> = {
  ok: "text-[color:var(--pr-ok-text)]",
  warn: "text-[color:var(--pr-warn-text)]",
  fail: "text-[color:var(--pr-fail-text)]",
};
const TONE_BG: Record<Tone, string> = {
  ok: "bg-[color:var(--pr-ok-bg)]",
  warn: "bg-[color:var(--pr-warn-bg)]",
  fail: "bg-[color:var(--pr-fail-bg)]",
};
const TONE_FILL: Record<Tone, string> = {
  ok: "bg-[color:var(--pr-ok-text)]",
  warn: "bg-[color:var(--pr-warn-text)]",
  fail: "bg-[color:var(--pr-fail-text)]",
};
const TONE_BORDER: Record<Tone, string> = {
  ok: "border-[color:var(--pr-ok-text)]",
  warn: "border-[color:var(--pr-warn-text)]",
  fail: "border-[color:var(--pr-fail-text)]",
};

/** `report.tech_stack` can carry the same technology twice under different casing (e.g. "Node.js" and "node.js") — visually identical once the chip's CSS uppercases it, so dedupe case-insensitively rather than showing the same chip twice. */
function uniqueCaseInsensitive(values: string[]): string[] {
  const seen = new Map<string, string>();
  for (const value of values) {
    const key = value.toLowerCase();
    if (!seen.has(key)) seen.set(key, value);
  }
  return [...seen.values()];
}

function scoreTone(score: number): Tone {
  if (score >= 80) return "ok";
  if (score >= 60) return "warn";
  return "fail";
}

function scoreBand(score: number): string {
  if (score >= 80) return "Excellent";
  if (score >= 60) return "Solid";
  return "Needs work";
}

function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "an unknown time";
  return (
    date.toLocaleString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "UTC",
    }) + " UTC"
  );
}

/** A slim 0-100 meter with quarter ticks — the same read as `<Verdict>`'s rule-fill, redrawn in print-safe flat color instead of an animated gradient. */
function ScoreMeter({ score, tone }: { score: number; tone: Tone }) {
  return (
    <div className="relative h-[8px] w-full overflow-hidden rounded-full bg-[color:var(--pr-rule)]/50">
      <div className={`h-full rounded-full ${TONE_FILL[tone]}`} style={{ width: `${Math.max(0, Math.min(100, score))}%` }} />
      {[25, 50, 75].map((mark) => (
        <span key={mark} className="absolute top-0 h-full w-px bg-white/60" style={{ left: `${mark}%` }} />
      ))}
    </div>
  );
}

function Chip({ children, tone }: { children: ReactNode; tone?: Tone }) {
  return (
    <span
      className={`inline-flex items-center rounded-chip border px-s2 py-[2px] font-data text-[10px] font-semibold uppercase tracking-[0.08em] ${
        tone
          ? `${TONE_BG[tone]} ${TONE_TEXT[tone]} border-transparent`
          : "border-[color:var(--pr-rule)] text-[color:var(--pr-text-lo)]"
      }`}
    >
      {children}
    </span>
  );
}

function SectionHeading({ eyebrow, title }: { eyebrow: string; title: string }) {
  return (
    <div className="mb-s3 flex items-baseline gap-s3 border-b-2 border-[color:var(--pr-text-hi)] pb-s2">
      <span className="font-data text-[10px] font-bold uppercase tracking-[0.14em] text-[color:var(--pr-signal)]">{eyebrow}</span>
      <h2 className="font-display text-[16px] font-bold text-[color:var(--pr-text-hi)]">{title}</h2>
    </div>
  );
}

function ComparativeStrip({ comparative }: { comparative: ComparativeResult }) {
  const aheadOfAverage = comparative.this_submission_score >= comparative.pool_average_score;
  return (
    <div className="mt-s4 flex flex-wrap items-center gap-s3 rounded-card border border-[color:var(--pr-rule)] bg-[color:var(--pr-bg-soft)] px-s4 py-s3">
      <span className="rounded-chip bg-[color:var(--pr-text-hi)] px-s3 py-s1 font-display text-[13px] font-bold text-white">
        #{comparative.rank_in_pool} of {comparative.total_submissions_in_pool}
      </span>
      <span className="font-data text-[11px] font-semibold uppercase tracking-[0.08em] text-[color:var(--pr-signal)]">
        {comparative.percentile_label}
      </span>
      <span className={`font-data text-[11px] font-semibold ${aheadOfAverage ? "text-[color:var(--pr-ok-text)]" : "text-[color:var(--pr-warn-text)]"}`}>
        {comparative.score_vs_average}
      </span>
      {comparative.unique_tech_stacks.slice(0, 2).map((entry) => (
        <span key={entry.tech} className="font-prose text-[11px] text-[color:var(--pr-text-lo)]">
          {entry.message}
        </span>
      ))}
    </div>
  );
}

function AgentSection({
  result,
  label,
}: {
  result: ReportAgentResult;
  label: string;
}) {
  const score = result.score_raw ?? 0;
  const tone = scoreTone(score);
  return (
    <section className="print-section-break mt-s7 pt-s6">
      <div className="flex flex-wrap items-center justify-between gap-s3">
        <SectionHeading eyebrow="Agent deep dive" title={label} />
      </div>

      <div className="flex flex-wrap items-center gap-s3">
        <span className="font-display text-[24px] font-bold leading-none text-[color:var(--pr-text-hi)]">{score.toFixed(1)}</span>
        <span className="font-data text-[11px] text-[color:var(--pr-text-lo)]">/ 100</span>
        <Chip tone={result.derivation === "ai" ? undefined : "warn"}>{result.derivation === "ai" ? "AI Analysis" : "Static Fallback"}</Chip>
        {result.confidence !== null && (
          <Chip>{Math.round(result.confidence * 100)}% confidence</Chip>
        )}
        {result.abstained && <Chip tone="warn">Static analysis only</Chip>}
      </div>
      <div className="mt-s2 max-w-[280px]">
        <ScoreMeter score={score} tone={tone} />
      </div>

      {result.abstained && result.abstain_reason && (
        <p className="mt-s3 font-prose text-[12px] italic leading-[1.55] text-[color:var(--pr-text-lo)]">{result.abstain_reason}</p>
      )}

      {result.reasoning && (
        <p className="mt-s4 max-w-[68ch] font-prose text-[13px] leading-[1.6] text-[color:var(--pr-text-hi)]">{result.reasoning}</p>
      )}

      {(result.strengths.length > 0 || result.weaknesses.length > 0) && (
        <div className="mt-s4 grid grid-cols-2 gap-s5">
          <div>
            <span className="font-data text-[10px] font-bold uppercase tracking-[0.1em] text-[color:var(--pr-ok-text)]">Strengths</span>
            <ul className="mt-s2 space-y-s1">
              {result.strengths.map((item, i) => (
                <li key={i} className="pl-s3 text-[12px] leading-[1.5] text-[color:var(--pr-text-mid)] [text-indent:-0.9em]">
                  <span className="text-[color:var(--pr-ok-text)]">＋ </span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <span className="font-data text-[10px] font-bold uppercase tracking-[0.1em] text-[color:var(--pr-fail-text)]">Watch for</span>
            <ul className="mt-s2 space-y-s1">
              {result.weaknesses.map((item, i) => (
                <li key={i} className="pl-s3 text-[12px] leading-[1.5] text-[color:var(--pr-text-mid)] [text-indent:-0.9em]">
                  <span className="text-[color:var(--pr-fail-text)]">－ </span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {result.evidence.length > 0 && (
        <div className="mt-s4">
          <span className="font-data text-[10px] font-bold uppercase tracking-[0.1em] text-[color:var(--pr-text-lo)]">Evidence</span>
          <div className="mt-s2 flex flex-col gap-s2">
            {result.evidence.map((item, i) => (
              <div key={i} className="break-inside-avoid rounded-card border-l-[3px] border-[color:var(--pr-signal)] bg-[color:var(--pr-bg-soft)] py-s2 pl-s3 pr-s3">
                <p className="font-prose text-[12px] font-semibold leading-[1.5] text-[color:var(--pr-text-hi)]">{item.finding}</p>
                <p className="mt-[2px] font-prose text-[11px] italic leading-[1.5] text-[color:var(--pr-text-lo)]">{item.impact}</p>
                {item.file_ref && (
                  <p className="mt-[2px] font-data text-[10px] text-[color:var(--pr-signal)]">{item.file_ref}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

/**
 * The document rendered into the PDF, invisible on screen (`.print-report` in
 * globals.css) and swapped in for the interactive dashboard only inside
 * `@media print` — a flat, paginated report instead of a screenshot of the
 * dark dashboard, since Radix `Tabs` unmounts every inactive panel and the
 * dark palette isn't meant for paper. Colors come from the `--pr-*` custom
 * properties (globals.css), the print equivalent of the screen design tokens
 * — a distinct, print-safe palette on purpose, not a subset of the app's own
 * semantic tokens (a static PDF has no confidence legend to stay consistent
 * with, so ok/warn/fail here read as a plain traffic-light score band).
 */
export function PrintReport({ submission, evaluation, submittedByName, agentLabel }: PrintReportProps) {
  const report = evaluation.report;
  if (!report) return null;

  const repoLabel = submission.team_name ?? submission.repo_name ?? submission.repo_url;
  const overallTone = scoreTone(report.scores.overall);
  const recommendations = [...report.recommendations].sort((a, b) => PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority]);

  return (
    <div className="print-report hidden font-prose text-[13px] leading-[1.5] text-[color:var(--pr-text-mid)]">
      {/* ── Masthead ─────────────────────────────────────────────── */}
      <header className="flex items-start justify-between gap-s5 border-b-[3px] border-[color:var(--pr-text-hi)] pb-s4">
        <div className="flex items-center gap-s3">
          <span className="flex h-[40px] w-[40px] shrink-0 items-center justify-center rounded-[10px] bg-[color:var(--pr-text-hi)] font-display text-[20px] font-bold text-white">
            E
          </span>
          <div>
            <p className="font-data text-[10px] font-bold uppercase tracking-[0.18em] text-[color:var(--pr-signal)]">
              Evalon · Automated Evaluation Report
            </p>
            <h1 className="font-display text-[22px] font-bold leading-tight text-[color:var(--pr-text-hi)]">{repoLabel}</h1>
          </div>
        </div>
        <div className="shrink-0 text-right font-data text-[10px] leading-[1.7] text-[color:var(--pr-text-lo)]">
          <p>Submitted {formatDate(submission.submitted_at)}</p>
          <p>Generated {formatDate(report.generated_at)}</p>
          {submittedByName && <p>By {submittedByName}</p>}
        </div>
      </header>

      {/* ── Hero score ───────────────────────────────────────────── */}
      <section className="mt-s6 flex flex-wrap items-center gap-s6 rounded-card bg-[color:var(--pr-bg-soft)] p-s5">
        <div className="flex items-baseline gap-s2">
          <span className={`font-display text-[52px] font-bold leading-none ${TONE_TEXT[overallTone]}`}>
            {report.scores.overall.toFixed(1)}
          </span>
          <span className="font-data text-[14px] font-semibold text-[color:var(--pr-text-lo)]">/100</span>
        </div>
        <div className="min-w-[220px] flex-1">
          <div className="flex items-center gap-s2">
            <Chip tone={overallTone}>{scoreBand(report.scores.overall)}</Chip>
            <Chip tone={report.degraded ? "warn" : undefined}>{report.degraded ? "Degraded" : "Complete"}</Chip>
          </div>
          <div className="mt-s2">
            <ScoreMeter score={report.scores.overall} tone={overallTone} />
          </div>
        </div>
      </section>

      {report.comparative && <ComparativeStrip comparative={report.comparative} />}

      <p className="mt-s5 max-w-[72ch] border-l-[3px] border-[color:var(--pr-signal)] bg-[color:var(--pr-bg-soft)] py-s3 pl-s4 font-prose text-[13px] italic leading-[1.6] text-[color:var(--pr-text-hi)]">
        {report.overall_assessment}
      </p>
      {report.degraded && report.degraded_explanation && (
        <p className="mt-s2 max-w-[72ch] border-l-[3px] border-[color:var(--pr-warn-text)] bg-[color:var(--pr-warn-bg)] py-s2 pl-s4 text-[12px] text-[color:var(--pr-warn-text)]">
          {report.degraded_explanation}
        </p>
      )}

      {report.tech_stack.length > 0 && (
        <div className="mt-s4 flex flex-wrap gap-s2">
          {report.project_type && <Chip tone="ok">{report.project_type}</Chip>}
          {uniqueCaseInsensitive(report.tech_stack)
            .filter((tech) => tech.toLowerCase() !== report.project_type?.toLowerCase())
            .map((tech) => (
              <Chip key={tech}>{tech}</Chip>
            ))}
        </div>
      )}

      {/* ── Scores by criterion ──────────────────────────────────── */}
      <div className="mt-s6">
        <SectionHeading eyebrow="Breakdown" title="Scores by Criterion" />
        <table className="w-full border-collapse text-left">
          <thead>
            <tr>
              <th className="pb-s2 pr-s3 font-data text-[10px] font-semibold uppercase tracking-[0.08em] text-[color:var(--pr-text-lo)]">
                Criterion
              </th>
              <th className="w-[180px] pb-s2 pr-s3 font-data text-[10px] font-semibold uppercase tracking-[0.08em] text-[color:var(--pr-text-lo)]">
                Score
              </th>
              <th className="w-[70px] pb-s2 pr-s3 font-data text-[10px] font-semibold uppercase tracking-[0.08em] text-[color:var(--pr-text-lo)]">
                Weight
              </th>
              <th className="w-[100px] pb-s2 font-data text-[10px] font-semibold uppercase tracking-[0.08em] text-[color:var(--pr-text-lo)]">
                Basis
              </th>
            </tr>
          </thead>
          <tbody>
            {report.scores.by_criterion.map((row, i) => {
              const tone = scoreTone(row.score);
              return (
                <tr key={row.criterion} className={i % 2 === 1 ? "bg-[color:var(--pr-bg-soft)]" : undefined}>
                  <td className="py-s2 pr-s3 font-semibold text-[color:var(--pr-text-hi)]">{row.criterion}</td>
                  <td className="py-s2 pr-s3">
                    <div className="flex items-center gap-s2">
                      <span className={`font-data text-[12px] font-bold ${TONE_TEXT[tone]}`}>{row.score.toFixed(1)}</span>
                      <div className="w-full min-w-[70px]">
                        <ScoreMeter score={row.score} tone={tone} />
                      </div>
                    </div>
                  </td>
                  <td className="py-s2 pr-s3 font-data text-[12px] text-[color:var(--pr-text-lo)]">{Math.round(row.weight * 100)}%</td>
                  <td className="py-s2">
                    <Chip tone={row.derivation === "ai" ? undefined : "warn"}>{row.derivation === "ai" ? "AI" : "Fallback"}</Chip>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* ── Strengths / Weaknesses ───────────────────────────────── */}
      <div className="mt-s6 grid grid-cols-2 gap-s5">
        <div className={`rounded-card border-l-[3px] ${TONE_BORDER.ok} bg-[color:var(--pr-bg-soft)] p-s4`}>
          <h2 className="font-display text-[14px] font-bold text-[color:var(--pr-ok-text)]">Strengths</h2>
          <ul className="mt-s3 space-y-s2">
            {report.strengths.map((item, i) => (
              <li key={i} className="pl-s3 text-[12px] leading-[1.5] text-[color:var(--pr-text-hi)] [text-indent:-0.9em]">
                <span className="text-[color:var(--pr-ok-text)]">＋ </span>
                {item}
              </li>
            ))}
          </ul>
        </div>
        <div className={`rounded-card border-l-[3px] ${TONE_BORDER.fail} bg-[color:var(--pr-bg-soft)] p-s4`}>
          <h2 className="font-display text-[14px] font-bold text-[color:var(--pr-fail-text)]">Weaknesses</h2>
          <ul className="mt-s3 space-y-s2">
            {report.weaknesses.map((item, i) => (
              <li key={i} className="pl-s3 text-[12px] leading-[1.5] text-[color:var(--pr-text-hi)] [text-indent:-0.9em]">
                <span className="text-[color:var(--pr-fail-text)]">－ </span>
                {item}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* ── Recommendations ──────────────────────────────────────── */}
      {recommendations.length > 0 && (
        <div className="mt-s6">
          <SectionHeading eyebrow="Next steps" title="Recommendations" />
          <div className="flex flex-col gap-s3">
            {recommendations.map((rec, i) => (
              <div key={i} className="break-inside-avoid rounded-card border border-[color:var(--pr-rule)] p-s3">
                <div className="flex items-center gap-s2">
                  <Chip tone={PRIORITY_TONE[rec.priority]}>{PRIORITY_LABEL[rec.priority]}</Chip>
                </div>
                <p className="mt-s2 font-prose text-[13px] font-semibold leading-[1.5] text-[color:var(--pr-text-hi)]">{rec.recommendation}</p>
                <p className="mt-[2px] font-prose text-[12px] leading-[1.5] text-[color:var(--pr-text-lo)]">{rec.rationale}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {report.architecture_notes && (
        <div className="mt-s6">
          <SectionHeading eyebrow="Architecture" title="Notes" />
          <p className="max-w-[72ch] font-prose text-[13px] leading-[1.6] text-[color:var(--pr-text-hi)]">{report.architecture_notes}</p>
        </div>
      )}

      {/* ── Per-agent deep dives ─────────────────────────────────── */}
      {report.agent_results.map((result) => (
        <AgentSection key={result.agent_id} result={result} label={agentLabel(result.agent_id)} />
      ))}

      <footer className="mt-s7 flex items-center justify-between border-t border-[color:var(--pr-rule)] pt-s3 font-data text-[10px] text-[color:var(--pr-text-lo)]">
        <span>Generated by EVALON on {formatDate(report.generated_at)}</span>
        <span>Every score traces to evidence observed in the repository.</span>
      </footer>
    </div>
  );
}
