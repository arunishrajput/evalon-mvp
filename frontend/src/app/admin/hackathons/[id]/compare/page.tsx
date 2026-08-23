"use client";

import * as React from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { motion, MotionConfig } from "framer-motion";
import { AdminShell } from "@/components/layout/AdminShell";
import { EmptyState } from "@/components/degradation/EmptyState";
import { Verdict } from "@/components/evaluation/Verdict";
import { HackathonAdminNav } from "../_components/HackathonAdminNav";
import { api, ApiError } from "@/lib/api";
import { pairEvidence } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { CompareResponse, CompareSubmission, Hackathon } from "@/lib/types";

/** Best/worst per criterion row, so a submission's relative strength (or weakness) is visible at a glance. */
function bestAndWorst(row: CompareSubmission[], criterion: string): { best: string | null; worst: string | null } {
  const scored = row
    .map((s) => ({ id: s.submission_id, score: s.scores_by_criterion.find((c) => c.criterion === criterion)?.score }))
    .filter((s): s is { id: string; score: number } => s.score !== undefined);
  if (scored.length < 2) return { best: null, worst: null };
  const best = scored.reduce((a, b) => (b.score > a.score ? b : a));
  const worst = scored.reduce((a, b) => (b.score < a.score ? b : a));
  return best.score === worst.score ? { best: null, worst: null } : { best: best.id, worst: worst.id };
}

function CompareContent({ hackathonId }: { hackathonId: string }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const submissionIds = searchParams.get("submission_ids") ?? "";

  const [hackathon, setHackathon] = React.useState<Hackathon | null>(null);
  const [compare, setCompare] = React.useState<CompareResponse | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    api
      .get<Hackathon>(`/api/v1/hackathons/${hackathonId}`)
      .then(setHackathon)
      .catch(() => undefined);

    if (!submissionIds) return;
    api
      .get<CompareResponse>(`/api/v1/compare/${hackathonId}?submission_ids=${encodeURIComponent(submissionIds)}`)
      .then(setCompare)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
  }, [hasHydrated, token, router, hackathonId, submissionIds]);

  const submissions = compare?.submissions ?? [];
  const criteria = React.useMemo(
    () => (submissions[0]?.scores_by_criterion ?? []).map((c) => c.criterion),
    [submissions],
  );

  return (
    <AdminShell hackathonContext={hackathon?.title}>
      <HackathonAdminNav hackathonId={hackathonId} />

      {!submissionIds && (
        <EmptyState
          title="No submissions selected"
          message="Select 2–3 rows on the Rankings tab and choose Compare selected."
        />
      )}

      {error && <EmptyState title="Couldn't load the comparison" message={error} tone="fail" />}

      {submissionIds && !error && !compare && (
        <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">Loading…</p>
      )}

      {submissionIds && !error && compare && submissions.length === 0 && (
        <EmptyState title="Nothing to compare" message="None of the selected submissions have a completed evaluation yet." />
      )}

      {submissions.length > 0 && (
        <MotionConfig reducedMotion="user">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
          className="overflow-x-auto"
        >
          <table className="w-full min-w-[560px] border-collapse">
            <thead>
              <tr className="border-b border-rule text-left">
                <th className="sticky left-0 bg-ink-0 px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo" />
                {submissions.map((s) => (
                  <th key={s.submission_id} className="min-w-[200px] px-s3 py-s2 align-bottom">
                    <p className="truncate font-prose text-[15px] font-semibold text-txt-hi">
                      {s.repo_name ?? "Untitled repository"}
                    </p>
                    <p className="truncate font-data text-[11px] uppercase tracking-[0.1em] text-txt-lo">
                      {s.participant_name} {s.rank !== null && `· Rank ${s.rank}`}
                    </p>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-rule">
                <td className="sticky left-0 bg-ink-0 px-s3 py-s3 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                  Overall
                </td>
                {submissions.map((s) => (
                  <td key={s.submission_id} className="px-s3 py-s3">
                    <div className="w-[160px]">
                      <Verdict
                        label="Overall"
                        score={s.final_score}
                        evidence={pairEvidence(s.strengths)}
                        derivation="ai"
                        size="compact"
                      />
                    </div>
                  </td>
                ))}
              </tr>

              {criteria.map((criterion) => {
                const { best, worst } = bestAndWorst(submissions, criterion);
                return (
                  <tr key={criterion} className="border-b border-rule">
                    <td className="sticky left-0 bg-ink-0 px-s3 py-s3 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                      {criterion}
                    </td>
                    {submissions.map((s) => {
                      const entry = s.scores_by_criterion.find((c) => c.criterion === criterion);
                      return (
                        <td
                          key={s.submission_id}
                          className={
                            best === s.submission_id
                              ? "bg-ok-wash px-s3 py-s3"
                              : worst === s.submission_id
                                ? "bg-warn-wash px-s3 py-s3"
                                : "px-s3 py-s3"
                          }
                        >
                          <div className="w-[160px]">
                            <Verdict
                              label={criterion}
                              score={entry?.score ?? 0}
                              evidence={pairEvidence(entry?.top_evidence)}
                              derivation="ai"
                              size="compact"
                            />
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                );
              })}

              <tr className="border-b border-rule">
                <td className="sticky left-0 bg-ink-0 px-s3 py-s3 align-top font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                  Tech stack
                </td>
                {submissions.map((s) => (
                  <td key={s.submission_id} className="px-s3 py-s3 align-top">
                    <ul className="flex flex-wrap gap-s1">
                      {s.tech_stack.map((tech) => (
                        <li
                          key={tech}
                          className="rounded-chip border border-rule-strong px-s2 py-s1 font-data text-[11px] uppercase leading-none tracking-[0.1em] text-txt-mid"
                        >
                          {tech}
                        </li>
                      ))}
                    </ul>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </motion.div>
        </MotionConfig>
      )}
    </AdminShell>
  );
}

export default function AdminHackathonComparePage() {
  const params = useParams<{ id: string }>();
  return (
    <React.Suspense fallback={null}>
      <CompareContent hackathonId={params.id} />
    </React.Suspense>
  );
}
