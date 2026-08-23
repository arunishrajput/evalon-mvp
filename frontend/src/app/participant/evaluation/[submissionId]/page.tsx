"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { motion, MotionConfig } from "framer-motion";
import { AppShell } from "@/components/layout/AppShell";
import { AuroraBackdrop } from "@/components/layout/AuroraBackdrop";
import { Button } from "@/components/ui/button";
import { ProgressStream } from "@/components/evaluation/ProgressStream";
import { Verdict } from "@/components/evaluation/Verdict";
import { ScoreRadarChart, type RadarCriterionDatum } from "@/components/evaluation/ScoreRadarChart";
import { CompareCard } from "@/components/evaluation/CompareCard";
import { AgentResultCard, StrengthWeaknessColumn } from "@/components/evaluation/AgentResultCard";
import { ConfidenceLegend } from "@/components/evaluation/ConfidenceLegend";
import { PrintReport } from "@/components/evaluation/PrintReport";
import { DegradedBanner } from "@/components/degradation/DegradedBanner";
import { EmptyState } from "@/components/degradation/EmptyState";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, ApiError } from "@/lib/api";
import { pairEvidence } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Evaluation, Submission } from "@/lib/types";

const AGENT_LABELS: Record<string, string> = {
  repo_understanding: "Repository Understanding",
  code_quality: "Code Quality",
  innovation: "Innovation",
};

const PRIORITY_CLASS: Record<"high" | "medium" | "low", string> = {
  high: "text-warn",
  medium: "text-txt-mid",
  low: "text-txt-lo",
};

function agentLabel(agentId: string): string {
  return AGENT_LABELS[agentId] ?? agentId.split("_").map((w) => w[0]?.toUpperCase() + w.slice(1)).join(" ");
}

function formatSubmittedAt(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "an unknown time";
  return date.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** Adds `.printing` (see `globals.css`) so charts skip their mid-print-blank animation, then opens the print dialog. */
function exportToPdf() {
  document.body.classList.add("printing");
  const cleanup = () => {
    document.body.classList.remove("printing");
    window.removeEventListener("afterprint", cleanup);
  };
  window.addEventListener("afterprint", cleanup);
  window.print();
}

/**
 * The report — the most important page in the product (design system §7).
 * `report.scores.by_criterion` is the single source of truth for every
 * displayed score (hero excluded, which sums them); agent cards and the
 * radar both look their numbers up from it by criterion name rather than
 * trusting `agent_results[].score_raw`, which the backend nulls out for an
 * abstained agent (`app/scoring/aggregator.py::agent_report_entry`).
 */
export default function EvaluationPage() {
  const router = useRouter();
  const params = useParams<{ submissionId: string }>();
  const submissionId = params.submissionId;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const user = useAuthStore((state) => state.user);

  const [submission, setSubmission] = React.useState<Submission | null>(null);
  const [evaluation, setEvaluation] = React.useState<Evaluation | null>(null);
  const [reportError, setReportError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (hasHydrated && !token) router.replace("/auth/login");
  }, [hasHydrated, token, router]);

  const fetchEvaluation = React.useCallback(() => {
    api
      .get<Evaluation>(`/api/v1/evaluations/${submissionId}`)
      .then((data) => {
        setEvaluation(data);
        setReportError(null);
      })
      .catch((err) => {
        if (err instanceof ApiError && err.errorCode === "not_found") return;
        setReportError(err instanceof ApiError ? err.message : "Something went wrong loading the report.");
      });
  }, [submissionId]);

  React.useEffect(() => {
    if (!hasHydrated || !token) return;
    fetchEvaluation();
    api
      .get<Submission>(`/api/v1/submissions/${submissionId}`)
      .then(setSubmission)
      .catch(() => undefined);
  }, [hasHydrated, token, submissionId, fetchEvaluation]);

  const report = evaluation?.report ?? null;
  const byCriterion = report?.scores.by_criterion ?? [];
  const criterionComparisons = report?.comparative?.criterion_comparisons ?? [];

  const radarData: RadarCriterionDatum[] = React.useMemo(
    () =>
      byCriterion.map((entry) => {
        const comparison = criterionComparisons.find((c) => c.criterion === entry.criterion);
        return {
          criterion: entry.criterion,
          score: entry.score,
          average: comparison?.pool_average ?? entry.score,
          derivation: entry.derivation,
          evidence: pairEvidence(entry.top_evidence),
        };
      }),
    [byCriterion, criterionComparisons],
  );

  const criterionByName = React.useMemo(() => new Map(byCriterion.map((c) => [c.criterion, c])), [byCriterion]);

  const submittedByName =
    submission && user?.id === submission.user_id ? (user.full_name ?? user.email) : null;

  return (
    <AppShell>
      <MotionConfig reducedMotion="user">
        <main className="screen-report mx-auto max-w-[1280px] px-s5 py-s8">
          {evaluation?.status === "degraded" && (
            <div className="mb-s6">
              <DegradedBanner
                message={
                  report?.degraded_explanation ??
                  "Part of this evaluation was scored from static analysis alone because an AI agent was unavailable."
                }
              />
            </div>
          )}

          <div className="relative overflow-hidden">
            <AuroraBackdrop variant="subtle" />
            <div className="relative z-10">
              <header className="mb-s6 flex flex-wrap items-start justify-between gap-s4">
                <div>
                  <h1 className="font-display text-[32px] font-bold leading-[1.15] tracking-[-0.02em] text-txt-hi">
                    Evaluation
                  </h1>
                  <p className="mt-s1 font-data text-[13px] text-txt-lo">
                    {submission?.team_name ?? submission?.repo_name ?? submission?.repo_url ?? "…"}
                    {submission && ` · submitted ${formatSubmittedAt(submission.submitted_at)}`}
                  </p>
                </div>
                {submission?.status === "completed" && (
                  <div className="no-print flex items-center gap-s3">
                    <Button variant="outline" size="sm" onClick={exportToPdf}>
                      Export PDF
                    </Button>
                    {user?.id === submission.user_id && (
                      <Button variant="outline" size="sm" asChild>
                        <Link href={`/participant/mentor/${submissionId}`}>Talk to your mentor</Link>
                      </Button>
                    )}
                  </div>
                )}
              </header>

              {report && (
                <section className="relative mb-s6">
                  <div
                    aria-hidden="true"
                    className="absolute -inset-6 -z-10 rounded-modal bg-[var(--signal-glow)] opacity-30 blur-[60px]"
                  />
                  <Verdict
                    label="Overall score"
                    score={report.scores.overall}
                    evidence={pairEvidence(report.strengths)}
                    derivation={report.degraded ? "fallback" : "ai"}
                    size="hero"
                  />
                </section>
              )}
            </div>
          </div>

          {report && radarData.length > 0 && (
            <section className="mb-s6 grid gap-s5 lg:grid-cols-2">
              <ScoreRadarChart data={radarData} />
              <CompareCard comparative={report.comparative} />
            </section>
          )}

        <section className="no-print mb-s6">
          <ProgressStream submissionId={submissionId} onTerminal={fetchEvaluation} />
        </section>

        {reportError && (
          <section className="mb-s6">
            <EmptyState title="Couldn't load the report" message={reportError} tone="fail" />
          </section>
        )}

        {report && (
          <>
            <Tabs defaultValue="overview">
              <TabsList>
                <TabsTrigger value="overview">Overview</TabsTrigger>
                {report.agent_results.map((row) => (
                  <TabsTrigger key={row.agent_id} value={row.agent_id}>
                    {agentLabel(row.agent_id)}
                  </TabsTrigger>
                ))}
                <TabsTrigger value="recommendations">Next</TabsTrigger>
              </TabsList>

              <TabsContent value="overview">
                <p className="max-w-[68ch] font-prose text-[15px] leading-[1.6] text-txt-mid">
                  {report.overall_assessment}
                </p>

                {report.tech_stack.length > 0 && (
                  <ul className="mt-s4 flex flex-wrap gap-s2">
                    {report.tech_stack.map((tech) => (
                      <li
                        key={tech}
                        className="rounded-chip border-2 border-rule-strong px-s3 py-s1 font-data text-[11px] uppercase leading-none tracking-[0.1em] text-txt-mid transition-colors duration-fast ease-evalon hover:border-pop hover:text-txt-hi"
                      >
                        {tech}
                      </li>
                    ))}
                  </ul>
                )}

                <div className="mt-s5 flex flex-col gap-s3 border-t border-rule pt-s5">
                  <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
                    Score by criterion
                  </span>
                  {byCriterion.map((entry) => (
                    <div key={entry.criterion} className="flex flex-wrap items-center justify-between gap-s3">
                      <span className="font-data text-[13px] uppercase tracking-[0.08em] text-txt-mid">
                        {entry.criterion}
                      </span>
                      <Verdict
                        label={entry.criterion}
                        score={entry.score}
                        evidence={pairEvidence(entry.top_evidence)}
                        derivation={entry.derivation}
                        size="compact"
                      />
                    </div>
                  ))}
                </div>

                <div className="mt-s5 flex flex-col gap-s5 border-t border-rule pt-s5 sm:flex-row sm:gap-s6">
                  <StrengthWeaknessColumn title="Strengths" items={report.strengths} />
                  <div className="hidden w-px self-stretch bg-rule sm:block" />
                  <StrengthWeaknessColumn title="Weaknesses" items={report.weaknesses} />
                </div>

                {report.architecture_notes && (
                  <p className="mt-s5 max-w-[68ch] border-t border-rule pt-s5 font-prose text-[15px] leading-[1.6] text-txt-mid">
                    {report.architecture_notes}
                  </p>
                )}
              </TabsContent>

              {report.agent_results.map((row) => {
                const criterionScore = criterionByName.get(row.criterion);
                return (
                  <TabsContent key={row.agent_id} value={row.agent_id}>
                    <AgentResultCard
                      agentLabel={agentLabel(row.agent_id)}
                      score={criterionScore?.score ?? 0}
                      evidence={pairEvidence(criterionScore?.top_evidence)}
                      derivation={criterionScore?.derivation ?? "fallback"}
                      result={row}
                    />
                  </TabsContent>
                );
              })}

              <TabsContent value="recommendations">
                {report.recommendations.length === 0 ? (
                  <EmptyState title="No recommendations" message="This submission scored well across every criterion." />
                ) : (
                  <ul className="flex flex-col gap-s4">
                    {report.recommendations.map((rec, index) => (
                      <motion.li
                        key={index}
                        initial={{ opacity: 0, y: 8 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.25, delay: index * 0.05, ease: [0.2, 0.8, 0.2, 1] }}
                        className="rounded-card border-2 border-rule bg-ink-50 p-s4 transition-colors duration-base ease-evalon hover:border-pop"
                      >
                        <span
                          className={`font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] ${PRIORITY_CLASS[rec.priority]}`}
                        >
                          {rec.priority} priority
                        </span>
                        <p className="mt-s2 font-prose text-[15px] leading-[1.6] text-txt-hi">{rec.recommendation}</p>
                        <p className="mt-s1 font-data text-[13px] text-txt-lo">{rec.rationale}</p>
                      </motion.li>
                    ))}
                  </ul>
                )}
              </TabsContent>
            </Tabs>

              <div className="mt-s6">
                <ConfidenceLegend />
              </div>
            </>
          )}
        </main>
      </MotionConfig>

      {submission && evaluation && (
        <PrintReport
          submission={submission}
          evaluation={evaluation}
          submittedByName={submittedByName}
          agentLabel={agentLabel}
        />
      )}
    </AppShell>
  );
}
