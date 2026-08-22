import type { Evaluation, Submission } from "@/lib/types";

export interface PrintReportProps {
  submission: Submission;
  evaluation: Evaluation;
  submittedByName: string | null;
  agentLabel: (agentId: string) => string;
}

function formatGeneratedAt(iso: string): string {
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

/**
 * The document rendered into the PDF, invisible on screen (`.print-report` in
 * globals.css) and swapped in for the interactive dashboard only inside
 * `@media print` — a flat, paginated report instead of a screenshot of the
 * dark dashboard, since Radix `Tabs` unmounts every inactive panel and the
 * dark palette isn't meant for paper. Colors come from the `--pr-*` custom
 * properties (globals.css), the print equivalent of the screen design tokens.
 */
export function PrintReport({ submission, evaluation, submittedByName, agentLabel }: PrintReportProps) {
  const report = evaluation.report;
  if (!report) return null;

  const repoLabel = submission.repo_name ?? submission.repo_url;
  const statusLabel = report.degraded ? "Degraded" : "Complete";

  return (
    <div className="print-report hidden font-prose text-[13px] leading-[1.5] text-[color:var(--pr-text-mid)]">
      <h1 className="text-[28px] font-bold leading-tight text-[color:var(--pr-signal)]">EVALON Evaluation Report</h1>
      <p className="mt-s1 text-[13px] text-[color:var(--pr-text-lo)]">
        {repoLabel}
        {submittedByName && ` — submitted by ${submittedByName}`}
      </p>

      <div className="mt-s5 flex items-baseline gap-s2">
        <span className="text-[40px] font-bold leading-none text-[color:var(--pr-signal)]">
          {report.scores.overall.toFixed(1)}
        </span>
        <span className="text-[16px] font-semibold text-[color:var(--pr-text-lo)]">/100</span>
      </div>
      <span
        className={
          "mt-s3 inline-block rounded-chip px-s2 py-s1 text-[11px] font-semibold uppercase tracking-[0.08em] " +
          (report.degraded
            ? "bg-[color:var(--pr-warn-bg)] text-[color:var(--pr-warn-text)]"
            : "bg-[color:var(--pr-ok-bg)] text-[color:var(--pr-ok-text)]")
        }
      >
        {statusLabel}
      </span>

      <p className="mt-s4 max-w-[68ch] text-[14px] text-[color:var(--pr-text-hi)]">{report.overall_assessment}</p>
      {report.degraded && report.degraded_explanation && (
        <p className="mt-s2 max-w-[68ch] text-[12px] text-[color:var(--pr-warn-text)]">{report.degraded_explanation}</p>
      )}

      <h2 className="mt-s6 border-b border-[color:var(--pr-rule)] pb-s2 text-[16px] font-bold text-[color:var(--pr-text-hi)]">
        Scores by Criterion
      </h2>
      <table className="mt-s3 w-full border-collapse text-left">
        <thead>
          <tr className="bg-[color:var(--pr-rule)]/40">
            <th className="border-b border-[color:var(--pr-rule)] py-s2 pr-s3 text-[11px] font-semibold uppercase tracking-[0.06em] text-[color:var(--pr-text-hi)]">
              Criterion
            </th>
            <th className="border-b border-[color:var(--pr-rule)] py-s2 pr-s3 text-[11px] font-semibold uppercase tracking-[0.06em] text-[color:var(--pr-text-hi)]">
              Score
            </th>
            <th className="border-b border-[color:var(--pr-rule)] py-s2 text-[11px] font-semibold uppercase tracking-[0.06em] text-[color:var(--pr-text-hi)]">
              Weight
            </th>
          </tr>
        </thead>
        <tbody>
          {report.scores.by_criterion.map((row) => (
            <tr key={row.criterion}>
              <td className="border-b border-[color:var(--pr-rule)] py-s2 pr-s3 text-[color:var(--pr-text-hi)]">
                {row.criterion}
              </td>
              <td className="border-b border-[color:var(--pr-rule)] py-s2 pr-s3">{row.score.toFixed(1)}</td>
              <td className="border-b border-[color:var(--pr-rule)] py-s2">{Math.round(row.weight * 100)}%</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="mt-s6 grid grid-cols-2 gap-s6">
        <div>
          <h2 className="border-b border-[color:var(--pr-rule)] pb-s2 text-[16px] font-bold text-[color:var(--pr-text-hi)]">
            Strengths
          </h2>
          <ul className="mt-s3 list-disc space-y-s1 pl-s5">
            {report.strengths.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
        <div>
          <h2 className="border-b border-[color:var(--pr-rule)] pb-s2 text-[16px] font-bold text-[color:var(--pr-text-hi)]">
            Weaknesses
          </h2>
          <ul className="mt-s3 list-disc space-y-s1 pl-s5">
            {report.weaknesses.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
      </div>

      {report.agent_results.map((result) => (
        <section key={result.agent_id} className="print-section-break mt-s6">
          <h2 className="border-b border-[color:var(--pr-rule)] pb-s2 text-[16px] font-bold text-[color:var(--pr-text-hi)]">
            {agentLabel(result.agent_id)} — {(result.score_raw ?? 0).toFixed(1)}/100
          </h2>
          {result.reasoning && <p className="mt-s3 max-w-[68ch] text-[14px] text-[color:var(--pr-text-hi)]">{result.reasoning}</p>}
          {result.evidence.length > 0 && (
            <div className="mt-s4 flex flex-col gap-s3">
              {result.evidence.map((item, i) => (
                <div key={i} className="border-l-2 border-[color:var(--pr-signal)] pl-s3">
                  <p className="font-semibold text-[color:var(--pr-text-hi)]">{item.finding}</p>
                  <p className="text-[12px] text-[color:var(--pr-text-lo)]">{item.impact}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      ))}

      <p className="mt-s7 border-t border-[color:var(--pr-rule)] pt-s3 text-[11px] text-[color:var(--pr-text-lo)]">
        Generated by EVALON on {formatGeneratedAt(report.generated_at)}
      </p>
    </div>
  );
}
