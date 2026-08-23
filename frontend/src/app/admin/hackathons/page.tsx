"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion, MotionConfig, type Variants } from "framer-motion";
import { AdminShell } from "@/components/layout/AdminShell";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/degradation/EmptyState";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { AdminHackathon, HackathonStatus, PaginatedResponse } from "@/lib/types";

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

const listContainer: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.06 } },
};

const listItem: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35, ease: [0.2, 0.8, 0.2, 1] } },
};

function HackathonRow({ hackathon }: { hackathon: AdminHackathon }) {
  return (
    <motion.li variants={listItem} whileHover={{ y: -2 }} transition={{ duration: 0.2, ease: [0.2, 0.8, 0.2, 1] }}>
      <Link
        href={`/admin/hackathons/${hackathon.id}`}
        className="flex items-center justify-between gap-s4 rounded-card border border-rule bg-ink-50 px-s4 py-s4 transition-colors duration-fast ease-evalon hover:border-rule-strong hover:bg-ink-100"
      >
        <div className="min-w-0">
          <p className="truncate font-prose text-[18px] font-semibold text-txt-hi">{hackathon.title}</p>
          <p className="mt-s1 font-data text-[13px] text-txt-lo">
            {hackathon.participant_count} participant{hackathon.participant_count === 1 ? "" : "s"} ·{" "}
            {hackathon.submission_count} submission{hackathon.submission_count === 1 ? "" : "s"}
          </p>
        </div>
        <span
          className={`shrink-0 font-data text-[11px] font-medium uppercase tracking-[0.14em] ${STATUS_TONE[hackathon.status]}`}
        >
          {STATUS_LABEL[hackathon.status]}
        </span>
      </Link>
    </motion.li>
  );
}

export default function AdminHackathonsPage() {
  const router = useRouter();
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const [hackathons, setHackathons] = React.useState<AdminHackathon[] | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    api
      .get<PaginatedResponse<AdminHackathon>>("/api/v1/admin/hackathons")
      .then((response) => setHackathons(response.items))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
  }, [hasHydrated, token, router]);

  return (
    <AdminShell>
      <MotionConfig reducedMotion="user">
        <div className="flex items-center justify-between gap-s4">
          <h1 className="font-data text-[28px] font-medium leading-[1.2] tracking-[-0.02em] text-txt-hi">Hackathons</h1>
          <Button asChild>
            <Link href="/admin/hackathons/new">Create hackathon</Link>
          </Button>
        </div>

        {error && (
          <div className="mt-s5">
            <EmptyState title="Couldn't load hackathons" message={error} tone="fail" />
          </div>
        )}

        {!error && hackathons === null && (
          <p className="mt-s5 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">Loading…</p>
        )}

        {!error && hackathons !== null && hackathons.length === 0 && (
          <div className="mt-s5">
            <EmptyState title="No hackathons yet" message="Hackathons created for this account will appear here." />
          </div>
        )}

        {!error && hackathons !== null && hackathons.length > 0 && (
          <motion.ul variants={listContainer} initial="hidden" animate="show" className="mt-s5 flex flex-col gap-s3">
            {hackathons.map((hackathon) => (
              <HackathonRow key={hackathon.id} hackathon={hackathon} />
            ))}
          </motion.ul>
        )}
      </MotionConfig>
    </AdminShell>
  );
}
