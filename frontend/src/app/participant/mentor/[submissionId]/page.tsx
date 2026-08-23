"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { AnimatePresence, motion, MotionConfig } from "framer-motion";
import { AppShell } from "@/components/layout/AppShell";
import { Verdict } from "@/components/evaluation/Verdict";
import { CompareCard } from "@/components/evaluation/CompareCard";
import { DegradedBanner } from "@/components/degradation/DegradedBanner";
import { EmptyState } from "@/components/degradation/EmptyState";
import { ModelQueueIndicator, type ModelQueueState } from "@/components/degradation/ModelQueueIndicator";
import { Button } from "@/components/ui/button";
import { useMentorChat, type ComposerState } from "@/hooks/useMentorChat";
import { api } from "@/lib/api";
import { cn, pairEvidence } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { ChatMessageResponse, Evaluation, Submission } from "@/lib/types";

const SUGGESTED_OPENERS = [
  "Why did I score lower on Innovation?",
  "What did teams above me do differently?",
  "What should I fix first?",
];

const QUEUE_STATE_FOR_COMPOSER: Record<ComposerState, ModelQueueState> = {
  idle: "idle",
  sending: "in_use",
  queued: "queued",
};

const QUEUE_LABEL_FOR_COMPOSER: Partial<Record<ComposerState, string>> = {
  sending: "MENTOR IS THINKING",
  queued: "MENTOR IS WAITING FOR THE MODEL",
};

function MessageBubble({ message }: { message: ChatMessageResponse }) {
  const isUser = message.role === "user";
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }}
      className={cn("flex", isUser ? "justify-end" : "justify-start")}
    >
      <div
        className={cn(
          "max-w-[80%] rounded-card px-s4 py-s3 font-prose text-[15px] leading-[1.6]",
          isUser ? "bg-cta text-txt-inv" : "border border-rule bg-ink-50 text-txt-hi",
        )}
      >
        {message.content || (!isUser ? "…" : "")}
      </div>
    </motion.div>
  );
}

/**
 * The mentor chatbot — Tier 2, cuttable, PRD Epic C3. Left panel condenses
 * the evaluation the participant already saw; right panel is the
 * conversation. Availability, degradation, and the queued-then-answered
 * path are all states to render (design system §6), never errors thrown at
 * the page.
 */
export default function MentorPage() {
  const router = useRouter();
  const params = useParams<{ submissionId: string }>();
  const submissionId = params.submissionId;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);

  const [submission, setSubmission] = React.useState<Submission | null>(null);
  const [evaluation, setEvaluation] = React.useState<Evaluation | null>(null);
  const [draft, setDraft] = React.useState("");
  const scrollAnchorRef = React.useRef<HTMLDivElement>(null);

  const chat = useMentorChat(hasHydrated && token ? submissionId : null);

  React.useEffect(() => {
    if (hasHydrated && !token) router.replace("/auth/login");
  }, [hasHydrated, token, router]);

  React.useEffect(() => {
    if (!hasHydrated || !token) return;
    api.get<Submission>(`/api/v1/submissions/${submissionId}`).then(setSubmission).catch(() => undefined);
    api.get<Evaluation>(`/api/v1/evaluations/${submissionId}`).then(setEvaluation).catch(() => undefined);
  }, [hasHydrated, token, submissionId]);

  React.useEffect(() => {
    scrollAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [chat.messages]);

  const report = evaluation?.report ?? null;
  const composerDisabled = chat.phase !== "ready" || chat.composerState !== "idle";

  function submit(text: string) {
    const trimmed = text.trim();
    if (!trimmed || composerDisabled) return;
    setDraft("");
    chat.sendMessage(trimmed);
  }

  return (
    <AppShell>
      <MotionConfig reducedMotion="user">
        <main className="mx-auto grid max-w-[1280px] gap-s5 px-s5 py-s8 lg:grid-cols-[360px_1fr]">
          <aside className="flex flex-col gap-s5">
            <header>
              <h1 className="font-data text-[20px] font-medium leading-[1.2] tracking-[-0.01em] text-txt-hi">
                Your mentor
              </h1>
              <p className="mt-s1 font-data text-[13px] text-txt-lo">
                {submission?.repo_name ?? submission?.repo_url ?? "…"}
              </p>
            </header>

            {report && (
              <div className="relative">
                <div
                  aria-hidden="true"
                  className="absolute -inset-4 -z-10 rounded-modal bg-[var(--signal-glow)] opacity-25 blur-[48px]"
                />
                <Verdict
                  label="Overall score"
                  score={report.scores.overall}
                  evidence={pairEvidence(report.strengths)}
                  derivation={report.degraded ? "fallback" : "ai"}
                  size="default"
                />
              </div>
            )}

            {report && <CompareCard comparative={report.comparative} />}
          </aside>

        <section className="flex min-h-[560px] flex-col rounded-card border border-rule bg-ink-50">
          {chat.degradedNotice && (
            <div className="p-s4 pb-0">
              <DegradedBanner title="Limited context." message={chat.degradedNotice} />
            </div>
          )}

          {chat.phase === "loading" && (
            <div className="flex flex-1 items-center justify-center p-s6">
              <EmptyState title="Loading" message="Preparing your mentor…" />
            </div>
          )}

          {chat.phase === "unavailable" && (
            <div className="flex flex-1 items-center justify-center p-s6">
              <EmptyState
                title="Mentor not ready"
                message={chat.reason ?? "Your mentor is being prepared. Check back soon."}
              />
            </div>
          )}

          {chat.phase === "ready" && (
            <>
              <div className="flex flex-1 flex-col gap-s3 overflow-y-auto p-s4">
                {chat.messages.length === 0 && (
                  <div className="flex flex-1 flex-col items-center justify-center gap-s3 py-s6 text-center">
                    <p className="font-prose text-[15px] text-txt-mid">
                      Ask your mentor about your evaluation.
                    </p>
                    <div className="flex flex-col gap-s2">
                      {SUGGESTED_OPENERS.map((opener) => (
                        <button
                          key={opener}
                          type="button"
                          onClick={() => submit(opener)}
                          disabled={composerDisabled}
                          className="rounded-card border border-rule-strong px-s4 py-s2 font-prose text-[13px] text-txt-hi transition-colors duration-fast ease-evalon hover:border-signal hover:bg-ink-100 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {opener}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <AnimatePresence initial={false}>
                  {chat.messages.map((message) => (
                    <MessageBubble key={message.id} message={message} />
                  ))}
                </AnimatePresence>
                {chat.error && (
                  <p className="font-prose text-[13px] text-fail" role="alert">
                    {chat.error}
                  </p>
                )}
                <div ref={scrollAnchorRef} />
              </div>

              <div className="border-t border-rule p-s4">
                {chat.composerState !== "idle" && (
                  <div className="mb-s3">
                    <ModelQueueIndicator
                      state={QUEUE_STATE_FOR_COMPOSER[chat.composerState]}
                      label={QUEUE_LABEL_FOR_COMPOSER[chat.composerState]}
                      className="static w-full"
                    />
                  </div>
                )}
                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    submit(draft);
                  }}
                  className="flex items-end gap-s3"
                >
                  <textarea
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" && !event.shiftKey) {
                        event.preventDefault();
                        submit(draft);
                      }
                    }}
                    disabled={composerDisabled}
                    rows={2}
                    placeholder={
                      chat.composerState === "queued"
                        ? "Mentor is waiting for the model."
                        : "Ask about your evaluation…"
                    }
                    className="flex-1 resize-none rounded-card border border-rule bg-ink-0 px-s3 py-s2 font-prose text-[15px] text-txt-hi placeholder:text-txt-lo focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-signal disabled:cursor-not-allowed disabled:opacity-50"
                  />
                  <Button type="submit" disabled={composerDisabled || !draft.trim()}>
                    Send
                  </Button>
                </form>
              </div>
            </>
          )}
        </section>
        </main>
      </MotionConfig>
    </AppShell>
  );
}
