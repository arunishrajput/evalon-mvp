"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { ProgressStream } from "@/components/evaluation/ProgressStream";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";

/**
 * Redirect target for a fresh submission. Renders only the live progress
 * stream — the report itself (hero Verdict, radar, comparative, tabs) is
 * Phase 12's scope, kept out of this context on purpose per the build plan.
 */
export default function EvaluationPage() {
  const router = useRouter();
  const params = useParams<{ submissionId: string }>();
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);

  React.useEffect(() => {
    if (hasHydrated && !token) router.replace("/auth/login");
  }, [hasHydrated, token, router]);

  return (
    <AppShell>
      <main className="mx-auto max-w-[640px] px-s5 py-s8">
        <h1 className="font-prose text-[24px] font-semibold leading-[1.3] text-txt-hi">Evaluating your submission</h1>
        <div className="mt-s6">
          <ProgressStream submissionId={params.submissionId} />
        </div>
        <p className="mt-s6 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
          The full report arrives in Phase 12.
        </p>
      </main>
    </AppShell>
  );
}
