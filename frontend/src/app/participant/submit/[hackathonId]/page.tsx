"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AnimatePresence, motion, MotionConfig } from "framer-motion";
import { AppShell } from "@/components/layout/AppShell";
import { AuroraBackdrop } from "@/components/layout/AuroraBackdrop";
import { EmptyState } from "@/components/degradation/EmptyState";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Hackathon, HackathonMe, Submission } from "@/lib/types";

// Mirrors `backend/app/pipeline/ingestion.py::_GITHUB_URL_RE` for instant
// client-side feedback. The server re-validates on submit regardless — this
// is a courtesy check only, never the source of truth.
const GITHUB_URL_RE = /^(?:https?:\/\/)?(?:www\.)?github\.com\/([\w.-]+)\/([\w.-]+?)(?:\.git)?\/?$/;

interface RepoPreview {
  fullName: string;
  description: string | null;
  language: string | null;
  sizeLabel: string;
}

function formatKbSize(sizeKb: number): string {
  if (sizeKb >= 1024) return `${(sizeKb / 1024).toFixed(1)} MB`;
  return `${sizeKb} KB`;
}

/** Debounced, unauthenticated fetch against the public GitHub API for a live preview.
 *
 * Aborts the previous in-flight fetch on every new keystroke — without this,
 * a slow, stale request can resolve after a newer one and overwrite the
 * correct preview with data for an already-abandoned URL.
 */
function useRepoPreview(repoUrl: string) {
  const [preview, setPreview] = React.useState<RepoPreview | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    const match = GITHUB_URL_RE.exec(repoUrl.trim());
    setPreview(null);
    setError(null);
    if (!match) return;

    const [, owner, repo] = match;
    const controller = new AbortController();
    setLoading(true);
    const timer = setTimeout(() => {
      fetch(`https://api.github.com/repos/${owner}/${repo}`, {
        headers: { Accept: "application/vnd.github+json" },
        signal: controller.signal,
      })
        .then(async (response) => {
          if (!response.ok) {
            throw new Error(
              response.status === 404
                ? "That repository is private or doesn't exist. Evalon can only read public repositories."
                : "Couldn't load a preview for that repository right now.",
            );
          }
          const data = await response.json();
          setPreview({
            fullName: data.full_name,
            description: data.description ?? null,
            language: data.language ?? null,
            sizeLabel: formatKbSize(data.size ?? 0),
          });
        })
        .catch((err: Error) => {
          if (err.name === "AbortError") return;
          setError(err.message);
        })
        .finally(() => setLoading(false));
    }, 400);

    return () => {
      clearTimeout(timer);
      controller.abort();
      setLoading(false);
    };
  }, [repoUrl]);

  return { preview, loading, error };
}

export default function SubmitRepositoryPage() {
  const router = useRouter();
  const params = useParams<{ hackathonId: string }>();
  const hackathonId = params.hackathonId;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);

  const [hackathon, setHackathon] = React.useState<Hackathon | null>(null);
  const [me, setMe] = React.useState<HackathonMe | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [teamName, setTeamName] = React.useState("");
  const [repoUrl, setRepoUrl] = React.useState("");
  const [submitError, setSubmitError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const urlIsWellFormed = GITHUB_URL_RE.test(repoUrl.trim());
  const { preview, loading: previewLoading, error: previewError } = useRepoPreview(repoUrl);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    api
      .get<Hackathon>(`/api/v1/hackathons/${hackathonId}`)
      .then(setHackathon)
      .catch((err) => setLoadError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
    api
      .get<HackathonMe>(`/api/v1/hackathons/${hackathonId}/me`)
      .then(setMe)
      .catch(() => {});
  }, [hasHydrated, token, hackathonId, router]);

  const alreadyHasLiveSubmission = !!me?.submission_status && me.submission_status !== "failed";

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitError(null);
    setSubmitting(true);
    try {
      try {
        await api.post(`/api/v1/hackathons/${hackathonId}/join`);
      } catch (err) {
        if (!(err instanceof ApiError) || err.errorCode !== "already_joined") throw err;
      }
      const submission = await api.post<Submission>("/api/v1/submissions", {
        hackathon_id: hackathonId,
        repo_url: repoUrl.trim(),
        team_name: teamName.trim(),
      });
      router.push(`/participant/evaluation/${submission.id}`);
    } catch (err) {
      setSubmitError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
      setSubmitting(false);
    }
  }

  return (
    <AppShell hackathonContext={hackathon?.title}>
      <MotionConfig reducedMotion="user">
        <main className="relative overflow-hidden">
          <AuroraBackdrop variant="ambient" />
          <div className="relative z-10 mx-auto max-w-[480px] px-s5 py-s8">
            <h1 className="font-display text-[28px] font-bold leading-[1.2] text-txt-hi">Submit repository</h1>

            {loadError && (
              <div className="mt-s5">
                <EmptyState title="Couldn't load this hackathon" message={loadError} tone="fail" />
              </div>
            )}

            {!loadError && hackathon && hackathon.status !== "active" && (
              <div className="mt-s5">
                <EmptyState
                  title="Not accepting submissions"
                  message="This hackathon isn't accepting submissions right now. Check back once the organizer opens it."
                />
              </div>
            )}

            {!loadError && hackathon && hackathon.status === "active" && alreadyHasLiveSubmission && (
              <div className="mt-s5">
                <EmptyState
                  title="You've already submitted"
                  message="You can only submit once per hackathon while your submission is in progress or evaluated."
                />
                <Button className="mt-s4" asChild>
                  <Link href={`/participant/evaluation/${me?.submission_id}`}>View your submission</Link>
                </Button>
              </div>
            )}

            {!loadError && hackathon && hackathon.status === "active" && !alreadyHasLiveSubmission && (
              <form onSubmit={handleSubmit} className="mt-s6 flex flex-col gap-s4">
                <div className="flex flex-col gap-s2">
                  <Label htmlFor="team-name">Team name</Label>
                  <Input
                    id="team-name"
                    type="text"
                    required
                    maxLength={100}
                    placeholder="What should we call your team?"
                    value={teamName}
                    onChange={(event) => setTeamName(event.target.value)}
                  />
                </div>

                <div className="flex flex-col gap-s2">
                  <Label htmlFor="repo-url">GitHub repository URL</Label>
                  <Input
                    id="repo-url"
                    type="text"
                    required
                    placeholder="https://github.com/owner/repo"
                    value={repoUrl}
                    onChange={(event) => setRepoUrl(event.target.value)}
                  />
                  {repoUrl.trim().length > 0 && !urlIsWellFormed && (
                    <p className="font-prose text-[13px] text-warn">
                      That doesn't look like a valid GitHub repository URL yet.
                    </p>
                  )}
                </div>

                {previewLoading && (
                  <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                    Looking up repository…
                  </p>
                )}
                {previewError && <p className="font-prose text-[13px] text-warn">{previewError}</p>}
                <AnimatePresence>
                  {preview && (
                    <motion.div
                      initial={{ opacity: 0, y: -6, height: 0 }}
                      animate={{ opacity: 1, y: 0, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
                      className="overflow-hidden rounded-card border-2 border-pop bg-ink-50 px-s4 py-s3"
                    >
                      <p className="font-prose text-[15px] font-medium text-txt-hi">{preview.fullName}</p>
                      {preview.description && (
                        <p className="mt-s1 font-prose text-[13px] leading-[1.5] text-txt-mid">{preview.description}</p>
                      )}
                      <p className="mt-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                        {[preview.language, preview.sizeLabel].filter(Boolean).join(" · ")}
                      </p>
                    </motion.div>
                  )}
                </AnimatePresence>

                {submitError && <p className="font-prose text-[13px] text-fail">{submitError}</p>}

                <Button type="submit" disabled={!urlIsWellFormed || !teamName.trim() || submitting}>
                  {submitting ? "Submitting…" : "Submit repository"}
                </Button>
              </form>
            )}
          </div>
        </main>
      </MotionConfig>
    </AppShell>
  );
}
