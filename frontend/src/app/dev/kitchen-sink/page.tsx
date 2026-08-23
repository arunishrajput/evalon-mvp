"use client";

import * as React from "react";
import { AppShell } from "@/components/layout/AppShell";
import { AdminRail } from "@/components/layout/AdminRail";
import { Verdict } from "@/components/evaluation/Verdict";
import { DegradedBanner } from "@/components/degradation/DegradedBanner";
import { AgentAbstainedBadge } from "@/components/degradation/AgentAbstainedBadge";
import { ModelQueueIndicator, type ModelQueueState } from "@/components/degradation/ModelQueueIndicator";
import { EmptyState } from "@/components/degradation/EmptyState";
import { ReconnectingStrip } from "@/components/degradation/ReconnectingStrip";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingBlip } from "@/components/ui/loading-blip";
import { BugSquashGame } from "@/components/evaluation/BugSquashGame";
import { ChaseProgress } from "@/components/evaluation/ChaseProgress";

function Section({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return (
    <section className="mt-s8">
      <div className="border-b-2 border-rule pb-s2">
        <h2 className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">{title}</h2>
        {note && <p className="mt-s1 font-prose text-[13px] text-txt-mid">{note}</p>}
      </div>
      <div className="mt-s4">{children}</div>
    </section>
  );
}

const MODEL_QUEUE_STATES: { state: ModelQueueState; queuedCount?: number; etaSeconds?: number }[] = [
  { state: "idle" },
  { state: "loading" },
  { state: "in_use", queuedCount: 1 },
  { state: "queued", etaSeconds: 45 },
  { state: "unreachable" },
];

const TYPE_SCALE: { role: string; className: string; sample: string }[] = [
  { role: "score-hero", className: "font-display text-[72px] leading-[0.9] tracking-[-0.03em] font-bold", sample: "84.2" },
  { role: "score-lg", className: "font-display text-[40px] leading-none tracking-[-0.02em] font-bold", sample: "78.3" },
  { role: "score-sm", className: "font-display text-[20px] leading-none tracking-[-0.01em] font-bold", sample: "62.0" },
  { role: "display", className: "font-display text-[28px] leading-[1.2] tracking-[-0.02em] font-bold", sample: "Hackathon Name" },
  { role: "h1", className: "font-display text-[24px] leading-[1.3] tracking-[-0.01em] font-bold", sample: "Section heading" },
  { role: "h2", className: "font-display text-[18px] leading-[1.4] font-bold", sample: "Card heading" },
  { role: "body", className: "font-prose text-[15px] leading-[1.6]", sample: "Narrative, evidence prose. Max 68ch." },
  { role: "label", className: "font-data text-[11px] leading-none tracking-[0.14em] uppercase font-medium", sample: "Eyebrow label" },
  { role: "data", className: "font-data text-[13px] leading-[1.4]", sample: "13 complex functions" },
];

const CONFIDENCE_LEGEND: { swatch: string; name: string; means: string }[] = [
  { swatch: "bg-signal", name: "Signal blue", means: "AI-derived, evidence-backed" },
  { swatch: "bg-warn", name: "Amber", means: "Deterministic fallback, degraded, or waiting" },
  { swatch: "bg-fail", name: "Red", means: "Hard failure only" },
  { swatch: "bg-rule-strong", name: "Graphite", means: "No data yet" },
  { swatch: "bg-ok", name: "Mint", means: "Verified complete (pipeline stages only)" },
];

/**
 * Dev-only: every component in every §6 degradation-matrix state, without
 * triggering each one for real. Rows this phase doesn't own a component for
 * yet (ProgressStream, mentor composer, leaderboard) are noted, not faked.
 */
export default function KitchenSinkPage() {
  return (
    <AppShell hackathonContext="Kitchen Sink">
      <main className="mx-auto max-w-[1000px] px-s5 py-s6">
        <h1 className="font-display text-[28px] font-bold text-txt-hi">/dev/kitchen-sink</h1>
        <p className="mt-s2 max-w-[68ch] font-prose text-[15px] leading-[1.6] text-txt-mid">
          Every component this phase built, in every state. ProgressStream (Phase 11), the mentor composer
          (Phase 14), and the leaderboard/comparison cards (Phase 12–13) aren't built yet — their matching
          §6 matrix rows are noted below rather than faked.
        </p>

        <Section title="Confidence legend">
          <ul className="flex flex-wrap gap-s5">
            {CONFIDENCE_LEGEND.map((entry) => (
              <li key={entry.name} className="flex items-center gap-s2">
                <span className={`h-[10px] w-[10px] rounded-full ${entry.swatch}`} />
                <span className="font-prose text-[13px] text-txt-mid">
                  <span className="font-medium text-txt-hi">{entry.name}</span> — {entry.means}
                </span>
              </li>
            ))}
          </ul>
        </Section>

        <Section title="Typography scale">
          <div className="flex flex-col gap-s3">
            {TYPE_SCALE.map((row) => (
              <div key={row.role} className="flex items-baseline gap-s5 border-b-2 border-rule pb-s3">
                <span className="w-[100px] shrink-0 whitespace-nowrap font-data text-[11px] uppercase tracking-[0.14em] text-txt-lo">
                  {row.role}
                </span>
                <span className={`${row.className} text-txt-hi`}>{row.sample}</span>
              </div>
            ))}
          </div>
        </Section>

        <Section title="Verdict — hero" note="derivation: ai">
          <Verdict
            label="Overall score"
            score={84.2}
            evidence={["Clean modular structure across 14 packages", "Comprehensive error handling in all API routes"]}
            derivation="ai"
            size="hero"
          />
        </Section>

        <Section title="Verdict — default">
          <div className="grid grid-cols-1 gap-s4 sm:grid-cols-2">
            <Verdict
              label="Code quality"
              score={78.3}
              evidence={["12 functions exceed cyclomatic complexity 10", "0% docstring coverage in core modules"]}
              derivation="ai"
            />
            <Verdict
              label="Innovation"
              score={54.0}
              evidence={["Scored from static analysis only", "Agent unavailable for this run"]}
              derivation="fallback"
            />
          </div>
        </Section>

        <Section title="Verdict — compact" note="Evidence hidden behind the popover — hover or tap the card.">
          <div className="flex flex-wrap gap-s4">
            <Verdict label="Repo understanding" score={91.5} evidence={["Evidence a", "Evidence b"]} derivation="ai" size="compact" />
            <Verdict label="Code quality" score={48.2} evidence={["Evidence a", "Evidence b"]} derivation="fallback" size="compact" />
          </div>
        </Section>

        <Section title="AgentAbstainedBadge">
          <div className="flex items-center gap-s3">
            <span className="font-data text-[20px] font-medium text-warn">54.0</span>
            <AgentAbstainedBadge />
          </div>
        </Section>

        <Section title="DegradedBanner — some agents abstained">
          <DegradedBanner message="Two of three AI agents were unavailable, so Code Quality and Innovation were scored from static analysis alone. Those scores are measured, not interpreted — they'll be less nuanced but they're not guesses." />
        </Section>

        <Section title="DegradedBanner — model unreachable">
          <DegradedBanner message="The model host is unreachable. Scored from static analysis." onLearnMore={() => {}} />
        </Section>

        <Section title="ModelQueueIndicator" note="Rendered static/stacked here for inspection — mounts fixed bottom-right in the app.">
          <div className="flex flex-col gap-s2">
            {MODEL_QUEUE_STATES.map((entry) => (
              <ModelQueueIndicator key={entry.state} {...entry} className="static w-[220px]" />
            ))}
          </div>
        </Section>

        <Section title="Empty / failure states">
          <div className="grid grid-cols-1 gap-s4 sm:grid-cols-2">
            <EmptyState
              title="No submissions yet"
              message="Share the hackathon link and they'll appear here as teams submit."
              action={{ label: "Copy link" }}
            />
            <EmptyState
              title="Comparison pending"
              message="Comparative analysis unlocks once three teams have been evaluated. Two so far."
            />
            <EmptyState
              title="Mentor preparing"
              message="Your mentor is indexing your repository. This takes about a minute."
            />
            <EmptyState
              title="Rankings not finalized"
              message="Rankings publish when the organizer finalizes."
            />
            <EmptyState
              title="Evaluation failed"
              message="Full evaluation couldn't complete. An organizer can retry."
              tone="fail"
              action={{ label: "Retry" }}
            />
          </div>
        </Section>

        <Section title="SSE dropped" note="Inline strip — auto-retry, no user action.">
          <ReconnectingStrip className="rounded-card border-2 border-warn-dim" />
        </Section>

        <Section title="LoadingBlip" note="Replaces every plain 'Loading…' text row in the app.">
          <div className="flex flex-col gap-s3">
            <LoadingBlip />
            <LoadingBlip label="Fetching rankings" />
          </div>
        </Section>

        <Section
          title="BugSquashGame"
          note="Mounted inside ProgressStream while an evaluation is actively running — click a bug before it wanders off."
        >
          <BugSquashGame className="max-w-[420px]" />
        </Section>

        <Section
          title="ChaseProgress"
          note="Mounted above the stage list in ProgressStream. The officer enters once the chase clears 28%; both runners tackle then cuff the instant the run is caught."
        >
          <div className="flex max-w-[420px] flex-col gap-s6">
            <ChaseProgress percent={10} caught={false} />
            <ChaseProgress percent={45} caught={false} />
            <ChaseProgress percent={90} caught={false} />
            <ChaseProgress percent={100} caught={true} />
          </div>
        </Section>

        <Section title="Admin rail">
          <div className="flex h-[220px] rounded-card border-2 border-rule">
            <AdminRail />
            <div className="flex-1 p-s4 font-prose text-[13px] text-txt-mid">Admin route content mounts here.</div>
          </div>
        </Section>

        <Section title="Form primitives">
          <div className="flex max-w-[320px] flex-col gap-s4">
            <div className="flex flex-col gap-s2">
              <Label htmlFor="ks-input">Email</Label>
              <Input id="ks-input" placeholder="you@example.com" />
            </div>
            <div className="flex gap-s2">
              <Button>Default</Button>
              <Button variant="outline">Outline</Button>
              <Button variant="ghost">Ghost</Button>
            </div>
          </div>
        </Section>

        <Section
          title="Not yet built"
          note="These §6 matrix rows need components owned by later phases."
        >
          <ul className="list-inside list-disc font-prose text-[13px] leading-[1.8] text-txt-mid">
            <li>Evaluation queued / cloning / analysing / model loading / model busy — ProgressStream (Phase 11)</li>
            <li>Chat queued — mentor composer (Phase 14)</li>
          </ul>
        </Section>
      </main>
    </AppShell>
  );
}
