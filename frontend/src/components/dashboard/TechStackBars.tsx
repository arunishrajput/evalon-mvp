import { EmptyState } from "@/components/degradation/EmptyState";

export interface TechStackBarsProps {
  techStackFrequency: Record<string, number>;
}

/** Horizontal bars sorted by count, tallest first — design system §5. */
export function TechStackBars({ techStackFrequency }: TechStackBarsProps) {
  const rows = Object.entries(techStackFrequency).sort((a, b) => b[1] - a[1]);

  if (rows.length === 0) {
    return (
      <EmptyState
        title="No tech stacks yet"
        message="Tech-stack frequency fills in as submissions are ingested."
      />
    );
  }

  const max = rows[0][1];

  return (
    <ul className="flex flex-col gap-s2">
      {rows.map(([tech, count]) => (
        <li key={tech} className="flex items-center gap-s3">
          <span className="w-[112px] shrink-0 truncate font-data text-[11px] font-medium uppercase tracking-[0.1em] text-txt-mid">
            {tech}
          </span>
          <div className="h-[10px] flex-1 overflow-hidden rounded-chip bg-rule">
            <div
              className="h-full bg-signal transition-[width] duration-slow ease-evalon"
              style={{ width: `${(count / max) * 100}%` }}
            />
          </div>
          <span className="w-[24px] shrink-0 text-right font-data text-[13px] tabular-nums text-txt-hi">{count}</span>
        </li>
      ))}
    </ul>
  );
}
