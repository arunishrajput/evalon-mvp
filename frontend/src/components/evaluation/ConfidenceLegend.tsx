"use client";

import { motion } from "framer-motion";

const LEGEND: { swatch: string; name: string; means: string }[] = [
  { swatch: "bg-signal", name: "Signal blue", means: "AI-derived, evidence-backed" },
  { swatch: "bg-warn", name: "Amber", means: "Deterministic fallback, degraded, or waiting" },
  { swatch: "bg-fail", name: "Red", means: "Hard failure only" },
  { swatch: "bg-rule-strong", name: "Graphite", means: "No data yet" },
  { swatch: "bg-ok", name: "Mint", means: "Verified complete" },
];

/**
 * Converts the color choice into an explainability feature — rendered once
 * on the evaluation page, per design system §1/§5. The five swatches are the
 * confidence-legend palette itself — untouched; the gradient top accent
 * decorates the card chrome only, never the swatches.
 */
export function ConfidenceLegend() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.4 }}
      transition={{ duration: 0.35, ease: [0.2, 0.8, 0.2, 1] }}
      className="relative overflow-hidden rounded-card border-2 border-rule bg-ink-50 px-s4 py-s3"
    >
      <div aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-aurora opacity-70" />
      <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-lo">
        What the colors mean
      </span>
      <ul className="mt-s3 flex flex-wrap gap-s5">
        {LEGEND.map((entry) => (
          <li key={entry.name} className="flex items-center gap-s2">
            <span className={`h-[10px] w-[10px] rounded-full ${entry.swatch}`} />
            <span className="font-prose text-[13px] text-txt-mid">
              <span className="font-medium text-txt-hi">{entry.name}</span> — {entry.means}
            </span>
          </li>
        ))}
      </ul>
    </motion.div>
  );
}
