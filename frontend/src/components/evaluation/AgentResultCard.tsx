"use client";

import { motion } from "framer-motion";
import { Verdict } from "./Verdict";
import { AgentAbstainedBadge } from "@/components/degradation/AgentAbstainedBadge";
import type { ReportAgentResult } from "@/lib/types";

export interface AgentResultCardProps {
  agentLabel: string;
  score: number;
  evidence: [string, string];
  derivation: "ai" | "fallback";
  result: ReportAgentResult;
}

export function StrengthWeaknessColumn({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="flex-1">
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
        {title}
      </span>
      {items.length === 0 ? (
        <p className="mt-s2 font-prose text-[13px] leading-[1.55] text-txt-lo">None recorded for this criterion.</p>
      ) : (
        <ul className="mt-s2 space-y-s2">
          {items.map((item) => (
            <li key={item} className="font-prose text-[13px] leading-[1.55] text-txt-mid">
              {item}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/**
 * Header + Verdict + strengths/weaknesses + full evidence (with file refs) +
 * a collapsed full-reasoning disclosure — design system §5.
 */
export function AgentResultCard({ agentLabel, score, evidence, derivation, result }: AgentResultCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.2, 0.8, 0.2, 1] }}
      className="rounded-card border border-rule bg-ink-50 p-s5 transition-colors duration-fast ease-evalon hover:border-rule-strong"
    >
      <div className="flex flex-wrap items-center justify-between gap-s3">
        <h2 className="font-prose text-[18px] font-semibold leading-[1.4] text-txt-hi">{agentLabel}</h2>
        <div className="flex items-center gap-s3">
          {result.abstained && <AgentAbstainedBadge />}
          <Verdict label={agentLabel} score={score} evidence={evidence} derivation={derivation} size="compact" />
        </div>
      </div>

      {result.abstained && result.abstain_reason && (
        <p className="mt-s3 font-prose text-[13px] leading-[1.55] text-txt-lo">{result.abstain_reason}</p>
      )}

      <div className="mt-s5 flex flex-col gap-s5 border-t border-rule pt-s5 sm:flex-row sm:gap-s6">
        <StrengthWeaknessColumn title="Strengths" items={result.strengths} />
        <div className="hidden w-px self-stretch bg-rule sm:block" />
        <StrengthWeaknessColumn title="Weaknesses" items={result.weaknesses} />
      </div>

      {result.evidence.length > 0 && (
        <div className="mt-s5 border-t border-rule pt-s5">
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
            Evidence
          </span>
          <ul className="mt-s3 flex flex-col gap-s3">
            {result.evidence.map((item, index) => (
              <li key={`${item.finding}-${index}`} className="flex flex-wrap items-baseline gap-s2">
                <span className="font-prose text-[13px] leading-[1.55] text-txt-mid">{item.finding}</span>
                <span className="rounded-chip border border-rule-strong px-s2 py-s1 font-data text-[11px] uppercase leading-none tracking-[0.1em] text-txt-lo">
                  {item.impact}
                </span>
                {item.file_ref && (
                  <span className="font-data text-[13px] text-txt-lo" title={item.file_ref}>
                    {item.file_ref}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.reasoning && (
        <details className="mt-s5 border-t border-rule pt-s5">
          <summary className="cursor-pointer font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo hover:text-txt-mid">
            Full reasoning
          </summary>
          <p className="mt-s3 max-w-[68ch] font-prose text-[15px] leading-[1.6] text-txt-mid">{result.reasoning}</p>
        </details>
      )}
    </motion.div>
  );
}
