"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { motion, MotionConfig } from "framer-motion";
import { AdminShell } from "@/components/layout/AdminShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/degradation/EmptyState";
import { CriteriaEditor } from "./_components/CriteriaEditor";
import { HackathonAdminNav } from "./_components/HackathonAdminNav";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type {
  Hackathon,
  HackathonStatus,
  Participant,
  PaginatedResponse,
  ProjectCategory,
  Ranking,
  Submission,
  SubmissionStatus,
} from "@/lib/types";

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

const CATEGORY_LABEL: Record<ProjectCategory, string> = {
  ai_ml: "AI / ML",
  blockchain: "Blockchain",
  cybersecurity: "Cybersecurity",
  web_dev: "Web Dev",
  mobile_dev: "Mobile Dev",
  data_science: "Data Science",
  devops_infra: "DevOps / Infra",
  game_dev: "Game Dev",
  other: "Other",
};

const CATEGORY_OPTIONS = Object.keys(CATEGORY_LABEL) as ProjectCategory[];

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
  const [editing, setEditing] = React.useState(false);
  const [editTitle, setEditTitle] = React.useState("");
  const [editDescription, setEditDescription] = React.useState("");
  const [deleteConfirming, setDeleteConfirming] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);
  const [categoryFilter, setCategoryFilter] = React.useState<ProjectCategory | "all">("all");
  const [categoryUpdatingId, setCategoryUpdatingId] = React.useState<string | null>(null);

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
  const criteriaReady = React.useMemo(() => {
    const criteria = hackathon?.criteria ?? [];
    if (criteria.length === 0) return false;
    const sum = criteria.reduce((total, c) => total + c.weight, 0);
    return Math.abs(sum - 1.0) <= 0.001;
  }, [hackathon]);

  const unsettledCount = (submissions ?? []).filter((s) => UNSETTLED.includes(s.status)).length;

  const visibleSubmissions = React.useMemo(() => {
    if (categoryFilter === "all") return submissions ?? [];
    return (submissions ?? []).filter((s) => s.category === categoryFilter);
  }, [submissions, categoryFilter]);

  const updateCategory = (submissionId: string, category: ProjectCategory) => {
    setCategoryUpdatingId(submissionId);
    setActionError(null);
    api
      .patch(`/api/v1/submissions/${submissionId}/category`, { category })
      .then(() => fetchAll())
      .catch((err) => setActionError(err instanceof ApiError ? err.message : "Something went wrong. Try again."))
      .finally(() => setCategoryUpdatingId(null));
  };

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


  const startEditing = () => {
    setEditTitle(hackathon?.title ?? "");
    setEditDescription(hackathon?.description ?? "");
    setEditing(true);
  };

  const saveEdit = (event: React.FormEvent) => {
    event.preventDefault();
    setActionPending(true);
    setActionError(null);
    api
      .patch(`/api/v1/hackathons/${hackathonId}`, { title: editTitle, description: editDescription || null })
      .then(() => {
        setEditing(false);
        return fetchAll();
      })
      .catch((err) => setActionError(err instanceof ApiError ? err.message : "Something went wrong. Try again."))
      .finally(() => setActionPending(false));
  };

  const confirmDelete = () => {
    setDeleting(true);
    setActionError(null);
    api
      .delete(`/api/v1/hackathons/${hackathonId}`)
      .then(() => router.push("/admin/hackathons"))
      .catch((err) => {
        setActionError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
        setDeleting(false);
        setDeleteConfirming(false);
      });
  };

  return (
    <AdminShell hackathonContext={hackathon?.title}>
      <MotionConfig reducedMotion="user">
      <HackathonAdminNav hackathonId={hackathonId} />

      {error && <EmptyState title="Couldn't load this hackathon" message={error} tone="fail" />}

      {!error && !hackathon && (
        <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">Loading…</p>
      )}

      {!error && hackathon && (
        <>
          {editing ? (
            <form onSubmit={saveEdit} className="flex max-w-[480px] flex-col gap-s3">
              <div className="flex flex-col gap-s2">
                <Label htmlFor="edit-title">Title</Label>
                <Input id="edit-title" required value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
              </div>
              <div className="flex flex-col gap-s2">
                <Label htmlFor="edit-description">Description</Label>
                <textarea
                  id="edit-description"
                  rows={3}
                  value={editDescription}
                  onChange={(e) => setEditDescription(e.target.value)}
                  className="flex w-full rounded-card border border-rule bg-ink-50 px-s3 py-s2 font-prose text-[15px] text-txt-hi focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal focus-visible:ring-offset-2 focus-visible:ring-offset-ink-0"
                />
              </div>
              <div className="flex items-center gap-s3">
                <Button type="submit" disabled={actionPending || !editTitle.trim()}>
                  Save
                </Button>
                <Button type="button" variant="outline" onClick={() => setEditing(false)} disabled={actionPending}>
                  Cancel
                </Button>
              </div>
            </form>
          ) : (
            <motion.header
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
              className="flex flex-wrap items-start justify-between gap-s4"
            >
              <div className="min-w-0">
                <h1 className="font-data text-[28px] font-medium leading-[1.2] tracking-[-0.02em] text-txt-hi">
                  {hackathon.title}
                </h1>
                <span
                  className={`mt-s2 inline-block font-data text-[11px] font-medium uppercase tracking-[0.14em] ${STATUS_TONE[hackathon.status]}`}
                >
                  {STATUS_LABEL[hackathon.status]}
                </span>
                {hackathon.description && (
                  <p className="mt-s2 max-w-[60ch] font-prose text-[13px] leading-[1.5] text-txt-mid">
                    {hackathon.description}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-s3">
                {hackathon.status === "draft" && (
                  <Button
                    onClick={() => advanceStatus("active")}
                    disabled={actionPending || !criteriaReady}
                    title={
                      !criteriaReady ? "Judging criteria must be set and weighted to sum to 100% first." : undefined
                    }
                  >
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
                    onClick={() => router.push(`/admin/hackathons/${hackathonId}/rankings`)}
                    disabled={unsettledCount > 0}
                    title={
                      unsettledCount > 0
                        ? `${unsettledCount} submission(s) are still being evaluated.`
                        : "Review the computed order, adjust if needed, then finalize."
                    }
                  >
                    Review &amp; finalize rankings
                  </Button>
                )}
                <Button type="button" variant="outline" size="sm" onClick={startEditing} disabled={actionPending}>
                  Edit
                </Button>
                {deleteConfirming ? (
                  <div className="flex items-center gap-s2">
                    <span className="font-prose text-[12px] text-fail">Delete permanently?</span>
                    <Button type="button" variant="outline" size="sm" onClick={confirmDelete} disabled={deleting}>
                      {deleting ? "Deleting…" : "Confirm"}
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setDeleteConfirming(false)}
                      disabled={deleting}
                    >
                      Cancel
                    </Button>
                  </div>
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setDeleteConfirming(true)}
                    disabled={actionPending}
                  >
                    Delete
                  </Button>
                )}
              </div>
            </motion.header>
          )}

          {actionError && (
            <div className="mt-s4">
              <EmptyState title="Couldn't complete that action" message={actionError} tone="fail" />
            </div>
          )}

          <section className="mt-s6">
            <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
              <span aria-hidden="true" className="mr-s2 inline-block h-[6px] w-[6px] rounded-full bg-aurora align-middle" />
              Judging criteria
            </span>
            {hackathon.status !== "draft" && (
              <p className="mt-s2 max-w-[60ch] font-prose text-[12px] leading-[1.5] text-txt-lo">
                Criteria lock once a hackathon opens for submissions — changing weights mid-run would invalidate
                scores already computed against them.
              </p>
            )}
            <CriteriaEditor
              hackathonId={hackathonId}
              criteria={hackathon.criteria}
              locked={hackathon.status !== "draft"}
              onSaved={fetchAll}
            />
          </section>

          <section className="mt-s6">
            <div className="flex flex-wrap items-center justify-between gap-s3">
              <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
                <span aria-hidden="true" className="mr-s2 inline-block h-[6px] w-[6px] rounded-full bg-aurora align-middle" />
                Submissions
              </span>
              {submissions !== null && submissions.length > 0 && (
                <div className="flex items-center gap-s2">
                  <Label htmlFor="category-filter" className="font-data text-[11px] uppercase tracking-[0.14em] text-txt-lo">
                    Category
                  </Label>
                  <select
                    id="category-filter"
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value as ProjectCategory | "all")}
                    className="h-8 rounded-card border border-rule bg-ink-50 px-s2 font-data text-[12px] text-txt-hi focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal focus-visible:ring-offset-2 focus-visible:ring-offset-ink-0"
                  >
                    <option value="all">All categories</option>
                    {CATEGORY_OPTIONS.map((category) => (
                      <option key={category} value={category}>
                        {CATEGORY_LABEL[category]}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>

            {submissions !== null && submissions.length === 0 && (
              <div className="mt-s3">
                <EmptyState
                  title="No submissions yet"
                  message="Share the hackathon link and they'll appear here as teams submit."
                />
              </div>
            )}

            {submissions !== null && submissions.length > 0 && visibleSubmissions.length === 0 && (
              <div className="mt-s3">
                <EmptyState
                  title="No submissions in this category"
                  message="Try a different category, or switch back to All categories."
                />
              </div>
            )}

            {visibleSubmissions.length > 0 && (
              <div className="mt-s3 overflow-x-auto rounded-card border border-rule">
                <table className="w-full border-collapse">
                  <thead>
                    <tr className="border-b border-rule text-left">
                      {["Repository", "Participant", "Category", "Status", "Score", ""].map((head) => (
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
                    {visibleSubmissions.map((submission) => {
                      const user = participantByUserId.get(submission.user_id);
                      const ranking = rankingBySubmission.get(submission.id);
                      return (
                        <tr
                          key={submission.id}
                          className="border-b border-rule transition-colors duration-fast ease-evalon last:border-b-0 hover:bg-ink-100"
                        >
                          <td className="max-w-[280px] truncate px-s3 py-s3 font-prose text-[13px] text-txt-hi">
                            {submission.repo_name ?? submission.repo_url}
                          </td>
                          <td className="px-s3 py-s3 font-data text-[13px] text-txt-mid">
                            {user ? (user.full_name ?? user.email) : "—"}
                          </td>
                          <td className="px-s3 py-s3">
                            <select
                              aria-label="Override category"
                              value={submission.category ?? ""}
                              disabled={categoryUpdatingId === submission.id}
                              onChange={(e) => updateCategory(submission.id, e.target.value as ProjectCategory)}
                              className="rounded-chip border border-rule bg-transparent px-s2 py-s1 font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal focus-visible:ring-offset-2 focus-visible:ring-offset-ink-0 disabled:opacity-50"
                            >
                              {!submission.category && <option value="">Uncategorized</option>}
                              {CATEGORY_OPTIONS.map((category) => (
                                <option key={category} value={category}>
                                  {CATEGORY_LABEL[category]}
                                </option>
                              ))}
                            </select>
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
      </MotionConfig>
    </AdminShell>
  );
}
