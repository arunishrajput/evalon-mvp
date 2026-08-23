"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion, MotionConfig, type Variants } from "framer-motion";
import { AppShell } from "@/components/layout/AppShell";
import { AuroraBackdrop } from "@/components/layout/AuroraBackdrop";
import { Button } from "@/components/ui/button";
import { LoadingBlip } from "@/components/ui/loading-blip";
import { EmptyState } from "@/components/degradation/EmptyState";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Hackathon, HackathonMe, HackathonStatus, PaginatedResponse } from "@/lib/types";

const listContainer: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.06 } },
};

const listItem: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.3, ease: [0.2, 0.8, 0.2, 1] } },
};

const STATUS_COPY: Record<HackathonStatus, { label: string; action: string | null }> = {
  draft: { label: "Not open yet", action: null },
  active: { label: "Open for submissions", action: "Submit repository" },
  evaluating: { label: "Evaluation in progress", action: null },
  finalized: { label: "Finalized", action: null },
};

const SUBMISSION_STATUS_LABEL: Record<string, string> = {
  pending: "Submitted — queued",
  cloning: "Submitted — cloning",
  analyzing: "Submitted — analyzing",
  evaluating: "Submitted — evaluating",
  completed: "Submitted — evaluated",
  failed: "Submission failed — you can resubmit",
};

function HackathonCard({ hackathon, me }: { hackathon: Hackathon; me: HackathonMe | undefined }) {
  const copy = STATUS_COPY[hackathon.status];
  const hasLiveSubmission = !!me?.submission_status && me.submission_status !== "failed";
  // Mirrors the backend gate in `_require_rankings_visible` (app/api/v1/rankings.py) — only
  // show the link when the participant-facing leaderboard would actually be visible to them.
  const canViewLeaderboard = hackathon.status === "finalized" || hackathon.settings.show_rankings_before_finalization;

  return (
    <motion.li
      variants={listItem}
      whileHover={{ y: -2 }}
      className="evalon-stamp flex items-center justify-between gap-s4 rounded-card border-2 border-rule bg-ink-50 px-s5 py-s4 hover:border-pop"
      style={{ "--stamp-color": "var(--violet-glow)" } as React.CSSProperties}
    >
      <div>
        <p className="font-prose text-[15px] font-medium text-txt-hi">{hackathon.title}</p>
        {hackathon.description && (
          <p className="mt-s1 max-w-[52ch] font-prose text-[13px] leading-[1.5] text-txt-mid">{hackathon.description}</p>
        )}
        <p className="mt-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
          {me?.submission_status ? SUBMISSION_STATUS_LABEL[me.submission_status] : copy.label}
        </p>
      </div>
      <div className="flex shrink-0 items-center gap-s2">
        {canViewLeaderboard && (
          <Button variant="outline" size="sm" asChild>
            <Link href={`/participant/leaderboard/${hackathon.id}`}>View leaderboard</Link>
          </Button>
        )}
        {hasLiveSubmission && me?.submission_status === "completed" && (
          <Button variant="outline" size="sm" asChild>
            <Link href={`/participant/evaluation/${me.submission_id}`}>View report</Link>
          </Button>
        )}
        {hasLiveSubmission && me?.submission_status !== "completed" && (
          <Button variant="outline" size="sm" asChild>
            <Link href={`/participant/evaluation/${me.submission_id}`}>View progress</Link>
          </Button>
        )}
        {!hasLiveSubmission && copy.action && (
          <Button size="sm" asChild>
            <Link href={`/participant/submit/${hackathon.id}`}>{copy.action}</Link>
          </Button>
        )}
      </div>
    </motion.li>
  );
}

export default function ParticipantHackathonsPage() {
  const router = useRouter();
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const [hackathons, setHackathons] = React.useState<Hackathon[] | null>(null);
  const [meByHackathon, setMeByHackathon] = React.useState<Record<string, HackathonMe>>({});
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    api
      .get<PaginatedResponse<Hackathon>>("/api/v1/hackathons")
      .then(async (response) => {
        setHackathons(response.items);
        const entries = await Promise.all(
          response.items.map(async (h) => {
            try {
              return [h.id, await api.get<HackathonMe>(`/api/v1/hackathons/${h.id}/me`)] as const;
            } catch {
              return null;
            }
          }),
        );
        setMeByHackathon(Object.fromEntries(entries.filter((e): e is readonly [string, HackathonMe] => e !== null)));
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
  }, [hasHydrated, token, router]);

  return (
    <AppShell>
      <MotionConfig reducedMotion="user">
        <main className="relative overflow-hidden">
          <AuroraBackdrop variant="ambient" />
          <div className="relative z-10 mx-auto max-w-[720px] px-s5 py-s8">
            <h1 className="font-display text-[28px] font-bold leading-[1.2] text-txt-hi">Hackathons</h1>

            {error && (
              <div className="mt-s5">
                <EmptyState title="Couldn't load hackathons" message={error} tone="fail" />
              </div>
            )}

            {!error && hackathons === null && (
              <LoadingBlip className="mt-s5" />
            )}

            {!error && hackathons !== null && hackathons.length === 0 && (
              <div className="mt-s5">
                <EmptyState title="No hackathons yet" message="Check back once an organizer opens one for submissions." />
              </div>
            )}

            {!error && hackathons !== null && hackathons.length > 0 && (
              <motion.ul variants={listContainer} initial="hidden" animate="show" className="mt-s5 flex flex-col gap-s3">
                {hackathons.map((hackathon) => (
                  <HackathonCard key={hackathon.id} hackathon={hackathon} me={meByHackathon[hackathon.id]} />
                ))}
              </motion.ul>
            )}
          </div>
        </main>
      </MotionConfig>
    </AppShell>
  );
}
