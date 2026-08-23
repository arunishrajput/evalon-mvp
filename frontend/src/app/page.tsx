"use client";

import Link from "next/link";
import { motion, MotionConfig, type Variants } from "framer-motion";
import { AppShell } from "@/components/layout/AppShell";
import { AuroraBackdrop } from "@/components/layout/AuroraBackdrop";
import { Verdict } from "@/components/evaluation/Verdict";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth";

// Easing matches the CSS --ease token exactly, so this JS-driven motion and
// the rest of the app's CSS-driven motion read as one motion language.
const heroContainer: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.12, delayChildren: 0.05 } },
};

const heroItem: Variants = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.2, 0.8, 0.2, 1] } },
};

const HOW_IT_WORKS = [
  {
    n: "01",
    name: "Clone",
    body: "Evalon clones the public repository. Nothing is installed or executed — only read.",
  },
  {
    n: "02",
    name: "Analyze",
    body: "Static analysis measures complexity, structure, and coverage. Three specialized agents interpret what those measurements mean.",
  },
  {
    n: "03",
    name: "Explain",
    body: "Every score ships with the two findings that produced it.",
  },
] as const;

export default function Home() {
  const user = useAuthStore((state) => state.user);

  return (
    <AppShell>
      <MotionConfig reducedMotion="user">
        <main className="relative overflow-hidden">
          <AuroraBackdrop variant="hero" />

          <div className="relative z-10 mx-auto max-w-[1280px] px-s5 py-s9">
            <motion.div variants={heroContainer} initial="hidden" animate="show">
              <div className="mx-auto max-w-[68ch] text-center">
                <motion.h1
                  variants={heroItem}
                  className="font-prose text-[28px] font-semibold leading-[1.3] tracking-[-0.01em] text-txt-hi sm:text-[32px]"
                >
                  Every score traces to <span className="bg-aurora bg-clip-text text-transparent">evidence</span> in
                  the repository.
                </motion.h1>
                <motion.p variants={heroItem} className="mt-s4 font-prose text-[15px] leading-[1.6] text-txt-mid">
                  Evalon reads every hackathon submission the way a senior engineer would — and shows its working.
                </motion.p>

                <motion.div variants={heroItem} className="mt-s6 flex items-center justify-center gap-s3">
                  {user ? (
                    user.role === "admin" ? (
                      <Button asChild>
                        <Link href="/admin/hackathons">Manage hackathons</Link>
                      </Button>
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
                </motion.div>
              </div>

              <motion.div variants={heroItem} className="relative mx-auto mt-s9 max-w-[420px]">
                <div
                  aria-hidden="true"
                  className="absolute -inset-6 -z-10 rounded-modal bg-[var(--signal-glow)] opacity-40 blur-[60px]"
                />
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
              </motion.div>
            </motion.div>

            <motion.div
              initial="hidden"
              whileInView="show"
              viewport={{ once: true, amount: 0.3 }}
              variants={heroContainer}
              className="mx-auto mt-s9 max-w-[880px]"
            >
              <p className="mb-s5 text-center font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                How it works
              </p>
              <div className="grid gap-s4 sm:grid-cols-3">
                {HOW_IT_WORKS.map((step) => (
                  <motion.div key={step.n} variants={heroItem} className="rounded-card border border-rule bg-ink-50 p-s5">
                    <span className="font-data text-[13px] font-medium text-signal">{step.n}</span>
                    <h3 className="mt-s2 font-data text-[13px] font-medium uppercase tracking-[0.14em] text-txt-hi">
                      {step.name}
                    </h3>
                    <p className="mt-s2 font-prose text-[15px] leading-[1.6] text-txt-mid">{step.body}</p>
                  </motion.div>
                ))}
              </div>
            </motion.div>
          </div>
        </main>
      </MotionConfig>
    </AppShell>
  );
}
