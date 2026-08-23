"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { MotionConfig } from "framer-motion";
import { AppShell } from "@/components/layout/AppShell";
import { AuroraBackdrop } from "@/components/layout/AuroraBackdrop";
import { EmptyState } from "@/components/degradation/EmptyState";
import { LoadingBlip } from "@/components/ui/loading-blip";
import { LeaderboardConfetti } from "@/components/leaderboard/LeaderboardConfetti";
import { LeaderboardRow } from "@/components/leaderboard/LeaderboardRow";
import { api, ApiError } from "@/lib/api";
import { pairEvidence } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Evaluation, Hackathon, Ranking } from "@/lib/types";

export default function ParticipantLeaderboardPage() {
  const router = useRouter();
  const params = useParams<{ hackathonId: string }>();
  const hackathonId = params.hackathonId;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);

  const [hackathon, setHackathon] = React.useState<Hackathon | null>(null);
  const [rankings, setRankings] = React.useState<Ranking[] | null>(null);
  const [mySubmissionId, setMySubmissionId] = React.useState<string | null>(null);
  const [myReport, setMyReport] = React.useState<Evaluation["report"]>(null);
  const [locked, setLocked] = React.useState(false);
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

    // Only the current user's own evaluation is fetched for evidence —
    // `_require_evaluation_access` (backend) denies every other submission,
    // so other rows render the bare `normalized_score` from `rankings` instead.
    api
      .get<Ranking>(`/api/v1/rankings/${hackathonId}/me`)
      .then((mine) => {
        setMySubmissionId(mine.submission_id);
        return api.get<Evaluation>(`/api/v1/evaluations/${mine.submission_id}`);
      })
      .then((evaluation) => setMyReport(evaluation.report))
      .catch(() => undefined);

    api
      .get<Ranking[]>(`/api/v1/rankings/${hackathonId}`)
      .then(setRankings)
      .catch((err) => {
        if (err instanceof ApiError && err.errorCode === "permission_denied") {
          setLocked(true);
          return;
        }
        setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
      });
  }, [hasHydrated, token, router, hackathonId]);

  const sortedRankings = React.useMemo(() => [...(rankings ?? [])].sort((a, b) => a.rank - b.rank), [rankings]);

  return (
    <AppShell hackathonContext={hackathon?.title}>
      <MotionConfig reducedMotion="user">
        <LeaderboardConfetti />
        <main className="relative overflow-hidden">
          <AuroraBackdrop variant="subtle" />
          <div className="relative z-10 mx-auto max-w-[720px] px-s5 py-s8">
            <h1 className="font-display text-[32px] font-bold leading-[1.15] tracking-[-0.02em] text-txt-hi">
              Leaderboard
            </h1>

            {locked && (
              <div className="mt-s5">
                <EmptyState title="Rankings not finalized" message="Rankings publish when the organizer finalizes." />
              </div>
            )}

            {error && (
              <div className="mt-s5">
                <EmptyState title="Couldn't load the leaderboard" message={error} tone="fail" />
              </div>
            )}

            {!locked && !error && rankings === null && (
              <LoadingBlip className="mt-s5" />
            )}

            {!locked && !error && rankings !== null && rankings.length === 0 && (
              <div className="mt-s5">
                <EmptyState title="No ranked submissions yet" message="Check back once submissions finish evaluating." />
              </div>
            )}

            {!locked && !error && rankings !== null && rankings.length > 0 && (
              <div className="mt-s5 flex flex-col gap-s2">
                {sortedRankings.map((r) => {
                  const isMine = r.submission_id === mySubmissionId;
                  return (
                    <LeaderboardRow
                      key={r.id}
                      rank={r.rank}
                      teamName={r.team_name}
                      repoName={r.repo_name}
                      participantName={r.participant_name}
                      score={isMine ? (myReport?.scores.overall ?? r.normalized_score ?? 0) : (r.normalized_score ?? 0)}
                      verdict={
                        isMine && myReport
                          ? { evidence: pairEvidence(myReport.strengths), derivation: myReport.degraded ? "fallback" : "ai" }
                          : undefined
                      }
                      percentile={r.percentile}
                      isCurrentUser={isMine}
                      href={isMine ? `/participant/evaluation/${r.submission_id}` : undefined}
                    />
                  );
                })}
              </div>
            )}
          </div>
        </main>
      </MotionConfig>
    </AppShell>
  );
}
