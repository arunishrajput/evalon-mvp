const LEGEND: { swatch: string; name: string; means: string }[] = [
  { swatch: "bg-signal", name: "Signal blue", means: "AI-derived, evidence-backed" },
  { swatch: "bg-warn", name: "Amber", means: "Deterministic fallback, degraded, or waiting" },
  { swatch: "bg-fail", name: "Red", means: "Hard failure only" },
  { swatch: "bg-rule-strong", name: "Graphite", means: "No data yet" },
  { swatch: "bg-ok", name: "Mint", means: "Verified complete" },
];

/**
 * Converts the color choice into an explainability feature — rendered once
 * on the evaluation page, per design system §1/§5.
 */
export function ConfidenceLegend() {
  return (
    <div className="rounded-card border border-rule bg-ink-50 px-s4 py-s3">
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
    </div>
  );
}
