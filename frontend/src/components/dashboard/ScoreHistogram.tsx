"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, XAxis, YAxis } from "recharts";
import { EmptyState } from "@/components/degradation/EmptyState";

export interface ScoreHistogramProps {
  scoreDistribution: Record<string, number>;
}

// Mirrors `_SCORE_BUCKET_LABELS` (backend/app/jobs/tasks.py) exactly, rather
// than trusting object key order over the wire.
const BUCKET_LABELS = Array.from({ length: 10 }, (_, i) => `${i * 10}-${i * 10 + 10}`);

/**
 * 10-point score buckets, signal-colored bars, hairline grid, no gridlines
 * on the value axis — design system §5.
 */
export function ScoreHistogram({ scoreDistribution }: ScoreHistogramProps) {
  const data = BUCKET_LABELS.map((bucket) => ({ bucket, count: scoreDistribution[bucket] ?? 0 }));
  const total = data.reduce((sum, row) => sum + row.count, 0);

  if (total === 0) {
    return (
      <EmptyState
        title="No scores yet"
        message="The score distribution fills in as submissions finish evaluating."
      />
    );
  }

  return (
    <div style={{ width: "100%", height: 240 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--rule)" />
          <XAxis
            dataKey="bucket"
            tick={{ fill: "var(--text-lo)", fontSize: 10, fontFamily: "var(--font-data)" }}
            axisLine={{ stroke: "var(--rule)" }}
            tickLine={false}
          />
          <YAxis hide allowDecimals={false} />
          <Bar dataKey="count" fill="var(--signal)" radius={[2, 2, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
