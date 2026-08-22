"use client";

import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { Verdict } from "@/components/evaluation/Verdict";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth";

export default function Home() {
  const user = useAuthStore((state) => state.user);

  return (
    <AppShell>
      <main className="mx-auto max-w-[1280px] px-s5 py-s9">
        <div className="mx-auto max-w-[68ch] text-center">
          <h1 className="font-prose text-[28px] font-semibold leading-[1.3] tracking-[-0.01em] text-txt-hi sm:text-[32px]">
            Every score traces to evidence in the repository.
          </h1>
          <p className="mt-s4 font-prose text-[15px] leading-[1.6] text-txt-mid">
            Evalon reads every hackathon submission the way a senior engineer would — and shows its working.
          </p>

          <div className="mt-s6 flex items-center justify-center gap-s3">
            {user ? (
              user.role === "admin" ? (
                <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-mid">
                  Signed in as admin · Hackathon management arrives in Phase 13.
                </p>
              ) : (
                <Button asChild>
                  <Link href="/participant/hackathons">Browse hackathons</Link>
                </Button>
              )
            ) : (
              <>
                <Button asChild>
                  <Link href="/auth/register">Submit repository</Link>
                </Button>
                <Button variant="outline" asChild>
                  <Link href="/auth/login">Log in</Link>
                </Button>
              </>
            )}
          </div>
        </div>

        <div className="mx-auto mt-s9 max-w-[420px]">
          <p className="mb-s3 text-center font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
            Example reading
          </p>
          <Verdict
            label="Code quality"
            score={78.3}
            evidence={["12 functions exceed cyclomatic complexity 10", "0% docstring coverage in core modules"]}
            derivation="ai"
            size="default"
          />
        </div>
      </main>
    </AppShell>
  );
}
