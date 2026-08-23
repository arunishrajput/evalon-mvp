"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { motion, MotionConfig } from "framer-motion";
import { AdminShell } from "@/components/layout/AdminShell";
import { EmptyState } from "@/components/degradation/EmptyState";
import { LiveDashboard } from "@/components/dashboard/LiveDashboard";
import { HackathonAdminNav } from "../_components/HackathonAdminNav";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Dashboard, Hackathon } from "@/lib/types";

export default function AdminHackathonDashboardPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const hackathonId = params.id;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);

  const [hackathon, setHackathon] = React.useState<Hackathon | null>(null);
  const [initialStats, setInitialStats] = React.useState<Dashboard | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    Promise.all([
      api.get<Hackathon>(`/api/v1/hackathons/${hackathonId}`),
      api.get<Dashboard>(`/api/v1/dashboard/${hackathonId}`),
    ])
      .then(([h, stats]) => {
        setHackathon(h);
        setInitialStats(stats);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
  }, [hasHydrated, token, router, hackathonId]);

  return (
    <AdminShell hackathonContext={hackathon?.title}>
      <HackathonAdminNav hackathonId={hackathonId} />

      {error && <EmptyState title="Couldn't load the dashboard" message={error} tone="fail" />}

      {!error && !initialStats && (
        <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">Loading…</p>
      )}

      {!error && initialStats && (
        <MotionConfig reducedMotion="user">
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
          >
            <LiveDashboard hackathonId={hackathonId} initialStats={initialStats} />
          </motion.div>
        </MotionConfig>
      )}
    </AdminShell>
  );
}
