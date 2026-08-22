"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AdminShell } from "@/components/layout/AdminShell";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/degradation/EmptyState";
import { HackathonAdminNav } from "./_components/HackathonAdminNav";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Hackathon, HackathonStatus, Participant, PaginatedResponse, Ranking, Submission, SubmissionStatus } from "@/lib/types";

const STATUS_LABEL: Record<HackathonStatus, string> = {
  draft: "Draft",
  active: "Active",
  evaluating: "Evaluating",
  finalized: "Finalized",
};

const STATUS_TONE: Record<HackathonStatus, string> = {
  draft: "text-txt-lo",
  active: "text-signal",
  evaluating: "text-warn",
  finalized: "text-ok",
};

const SUBMISSION_STATUS_LABEL: Record<SubmissionStatus, string> = {
  pending: "Pending",
  cloning: "Cloning",
  analyzing: "Analyzing",
  evaluating: "Evaluating",
  completed: "Completed",
  failed: "Failed",
};

const UNSETTLED: SubmissionStatus[] = ["pending", "cloning", "analyzing", "evaluating"];

export default function AdminHackathonDetailPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const hackathonId = params.id;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);

  const [hackathon, setHackathon] = React.useState<Hackathon | null>(null);
  const [submissions, setSubmissions] = React.useState<Submission[] | null>(null);
  const [participants, setParticipants] = React.useState<Participant[] | null>(null);
  const [rankings, setRankings] = React.useState<Ranking[] | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [actionError, setActionError] = React.useState<string | null>(null);
  const [actionPending, setActionPending] = React.useState(false);

  const fetchAll = React.useCallback(() => {
    Promise.all([
      api.get<Hackathon>(`/api/v1/hackathons/${hackathonId}`),
      api.get<PaginatedResponse<Submission>>(`/api/v1/hackathons/${hackathonId}/submissions?page_size=100`),
      api.get<PaginatedResponse<Participant>>(`/api/v1/hackathons/${hackathonId}/participants?page_size=100`),
      api.get<Ranking[]>(`/api/v1/rankings/${hackathonId}`).catch(() => []),
    ])
      .then(([h, subs, parts, ranks]) => {
        setHackathon(h);
        setSubmissions(subs.items);
        setParticipants(parts.items);
        setRankings(ranks);
        setError(null);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
  }, [hackathonId]);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    fetchAll();
  }, [hasHydrated, token, router, fetchAll]);

  const participantByUserId = React.useMemo(
    () => new Map((participants ?? []).map((p) => [p.user_id, p.user])),
    [participants],
  );
  const rankingBySubmission = React.useMemo(
    () => new Map((rankings ?? []).map((r) => [r.submission_id, r])),
    [rankings],
  );

  const unsettledCount = (submissions ?? []).filter((s) => UNSETTLED.includes(s.status)).length;

  const runTransition = (action: () => Promise<unknown>) => {
    setActionPending(true);
    setActionError(null);
    action()
      .then(() => fetchAll())
      .catch((err) => setActionError(err instanceof ApiError ? err.message : "Something went wrong. Try again."))
      .finally(() => setActionPending(false));
  };

  const advanceStatus = (status: HackathonStatus) =>
    runTransition(() => api.patch(`/api/v1/hackathons/${hackathonId}/status`, { status }));

  const finalize = () => runTransition(() => api.post(`/api/v1/hackathons/${hackathonId}/finalize`));

  return (
    <AdminShell hackathonContext={hackathon?.title}>
      <HackathonAdminNav hackathonId={hackathonId} />

      {error && <EmptyState title="Couldn't load this hackathon" message={error} tone="fail" />}

      {!error && !hackathon && (
        <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">Loading…</p>
      )}

      {!error && hackathon && (
        <>
          <header className="flex flex-wrap items-start justify-between gap-s4">
            <div>
              <h1 className="font-data text-[28px] font-medium leading-[1.2] tracking-[-0.02em] text-txt-hi">
                {hackathon.title}
              </h1>
              <span
                className={`mt-s2 inline-block font-data text-[11px] font-medium uppercase tracking-[0.14em] ${STATUS_TONE[hackathon.status]}`}
              >
                {STATUS_LABEL[hackathon.status]}
              </span>
            </div>

            <div className="flex items-center gap-s3">
              {hackathon.status === "draft" && (
                <Button onClick={() => advanceStatus("active")} disabled={actionPending}>
                  Open for submissions
                </Button>
              )}
              {hackathon.status === "active" && (
                <Button onClick={() => advanceStatus("evaluating")} disabled={actionPending}>
                  Start evaluating
                </Button>
              )}
              {hackathon.status === "evaluating" && (
                <Button
                  onClick={finalize}
                  disabled={actionPending || unsettledCount > 0}
                  title={unsettledCount > 0 ? `${unsettledCount} submission(s) are still being evaluated.` : undefined}
                >
                  Finalize rankings
                </Button>
              )}
            </div>
          </header>

          {actionError && (
            <div className="mt-s4">
              <EmptyState title="Couldn't complete that action" message={actionError} tone="fail" />
            </div>
          )}

          <section className="mt-s6">
            <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
              Submissions
            </span>

            {submissions !== null && submissions.length === 0 && (
              <div className="mt-s3">
                <EmptyState
                  title="No submissions yet"
                  message="Share the hackathon link and they'll appear here as teams submit."
                />
              </div>
            )}

            {submissions !== null && submissions.length > 0 && (
              <div className="mt-s3 overflow-x-auto rounded-card border border-rule">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="border-b border-rule text-left">
                      {["Repository", "Participant", "Status", "Score", ""].map((head) => (
                        <th
                          key={head}
                          className="px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo"
                        >
                          {head}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {submissions.map((submission) => {
                      const user = participantByUserId.get(submission.user_id);
                      const ranking = rankingBySubmission.get(submission.id);
                      return (
                        <tr key={submission.id} className="border-b border-rule last:border-b-0">
                          <td className="max-w-[280px] truncate px-s3 py-s3 font-prose text-[13px] text-txt-hi">
                            {submission.repo_name ?? submission.repo_url}
                          </td>
                          <td className="px-s3 py-s3 font-data text-[13px] text-txt-mid">
                            {user ? (user.full_name ?? user.email) : "—"}
                          </td>
                          <td className="px-s3 py-s3 font-data text-[13px] uppercase tracking-[0.08em] text-txt-mid">
                            {SUBMISSION_STATUS_LABEL[submission.status]}
                          </td>
                          {/* Bare number, not `Verdict` — the evidence-backed breakdown lives one click away on the Rankings tab; fetching every row's report here just for this overview column would duplicate that page's work. */}
                          <td className="px-s3 py-s3 font-data text-[13px] tabular-nums text-txt-hi">
                            {ranking?.normalized_score !== null && ranking?.normalized_score !== undefined
                              ? ranking.normalized_score.toFixed(1)
                              : "—"}
                          </td>
                          <td className="px-s3 py-s3 text-right">
                            {submission.status === "completed" && (
                              <Link
                                href={`/participant/evaluation/${submission.id}`}
                                className="font-prose text-[13px] text-signal hover:underline"
                              >
                                View report →
                              </Link>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </AdminShell>
  );
}
