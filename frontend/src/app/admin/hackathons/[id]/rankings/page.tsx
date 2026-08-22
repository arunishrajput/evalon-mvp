"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { AdminShell } from "@/components/layout/AdminShell";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/degradation/EmptyState";
import { Verdict } from "@/components/evaluation/Verdict";
import { HackathonAdminNav } from "../_components/HackathonAdminNav";
import { useDashboardStream } from "@/hooks/useDashboardStream";
import { api, ApiError } from "@/lib/api";
import { pairEvidence } from "@/lib/utils";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Criterion, Evaluation, Hackathon, Ranking } from "@/lib/types";

const MAX_COMPARE = 3;

function percentileLabel(percentile: number): string {
  return `Top ${Math.max(0, Math.round(100 - percentile))}%`;
}

function toCsvField(value: string | number): string {
  const str = String(value);
  return /[",\n]/.test(str) ? `"${str.replace(/"/g, '""')}"` : str;
}

function downloadCsv(filename: string, rows: (string | number)[][]) {
  const csv = rows.map((row) => row.map(toCsvField).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function AdminHackathonRankingsPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const hackathonId = params.id;
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const { rankingsVersion } = useDashboardStream(hackathonId);

  const [hackathon, setHackathon] = React.useState<Hackathon | null>(null);
  const [rankings, setRankings] = React.useState<Ranking[] | null>(null);
  const [reports, setReports] = React.useState<Map<string, Evaluation["report"]>>(new Map());
  const [error, setError] = React.useState<string | null>(null);
  const [selected, setSelected] = React.useState<Set<string>>(new Set());

  const fetchAll = React.useCallback(() => {
    Promise.all([api.get<Hackathon>(`/api/v1/hackathons/${hackathonId}`), api.get<Ranking[]>(`/api/v1/rankings/${hackathonId}`)])
      .then(async ([h, ranks]) => {
        setHackathon(h);
        setRankings(ranks);
        const entries = await Promise.all(
          ranks.map(async (r) => {
            try {
              const evaluation = await api.get<Evaluation>(`/api/v1/evaluations/${r.submission_id}`);
              return [r.submission_id, evaluation.report] as const;
            } catch {
              return [r.submission_id, null] as const;
            }
          }),
        );
        setReports(new Map(entries));
        setError(null);
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Something went wrong. Try again."));
  }, [hackathonId]);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    fetchAll();
  }, [hasHydrated, token, router, fetchAll]);

  // `rankings_updated` fires whenever a fresh evaluation shifts the pool — refetch rather than
  // parse the event payload ourselves, since ranks/percentiles interleave across every submission.
  React.useEffect(() => {
    if (rankingsVersion > 0) fetchAll();
  }, [rankingsVersion, fetchAll]);

  const criteria: Criterion[] = React.useMemo(
    () => [...(hackathon?.criteria ?? [])].sort((a, b) => a.display_order - b.display_order),
    [hackathon],
  );

  const sortedRankings = React.useMemo(() => [...(rankings ?? [])].sort((a, b) => a.rank - b.rank), [rankings]);

  const toggleSelect = (submissionId: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(submissionId)) {
        next.delete(submissionId);
      } else if (next.size < MAX_COMPARE) {
        next.add(submissionId);
      }
      return next;
    });
  };

  const exportCsv = () => {
    const header = ["Rank", "Repository", "Participant", "Overall", ...criteria.map((c) => c.name), "Percentile"];
    const rows = sortedRankings.map((r) => {
      const report = reports.get(r.submission_id);
      const byCriterion = new Map((report?.scores.by_criterion ?? []).map((c) => [c.criterion, c.score]));
      return [
        r.rank,
        r.repo_name ?? "",
        r.participant_name ?? "",
        report?.scores.overall.toFixed(1) ?? "",
        ...criteria.map((c) => byCriterion.get(c.name)?.toFixed(1) ?? ""),
        r.percentile !== null ? percentileLabel(r.percentile) : "",
      ];
    });
    downloadCsv(`${hackathon?.title ?? "rankings"}.csv`, [header, ...rows]);
  };

  return (
    <AdminShell hackathonContext={hackathon?.title}>
      <HackathonAdminNav hackathonId={hackathonId} />

      {error && <EmptyState title="Couldn't load rankings" message={error} tone="fail" />}

      {!error && rankings === null && (
        <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">Loading…</p>
      )}

      {!error && rankings !== null && rankings.length === 0 && (
        <EmptyState title="No ranked submissions yet" message="Rankings fill in as submissions finish evaluating." />
      )}

      {!error && rankings !== null && rankings.length > 0 && (
        <>
          <div className="mb-s4 flex items-center justify-between gap-s3">
            <p className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
              {rankings.length} ranked submission{rankings.length === 1 ? "" : "s"}
            </p>
            <div className="flex items-center gap-s3">
              {selected.size > 0 && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => router.push(`/admin/hackathons/${hackathonId}/compare?submission_ids=${[...selected].join(",")}`)}
                >
                  Compare selected ({selected.size})
                </Button>
              )}
              <Button variant="outline" size="sm" onClick={exportCsv}>
                Export CSV
              </Button>
            </div>
          </div>

          <div className="overflow-x-auto rounded-card border border-rule">
            <table className="w-full border-collapse">
              <thead>
                <tr className="border-b border-rule text-left">
                  <th className="px-s3 py-s2" />
                  <th className="px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                    Rank
                  </th>
                  <th className="px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                    Project
                  </th>
                  <th className="px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                    Overall
                  </th>
                  {criteria.map((c) => (
                    <th
                      key={c.id}
                      className="px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo"
                    >
                      {c.name}
                    </th>
                  ))}
                  <th className="px-s3 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">
                    Percentile
                  </th>
                </tr>
              </thead>
              <tbody>
                {sortedRankings.map((r) => {
                  const report = reports.get(r.submission_id);
                  const byCriterion = new Map((report?.scores.by_criterion ?? []).map((c) => [c.criterion, c]));
                  return (
                    <tr key={r.id} className="border-b border-rule last:border-b-0">
                      <td className="px-s3 py-s3">
                        <input
                          type="checkbox"
                          checked={selected.has(r.submission_id)}
                          onChange={() => toggleSelect(r.submission_id)}
                          disabled={!selected.has(r.submission_id) && selected.size >= MAX_COMPARE}
                          aria-label={`Select ${r.repo_name ?? "submission"} for comparison`}
                          className="h-4 w-4 accent-signal"
                        />
                      </td>
                      <td className="px-s3 py-s3 font-data text-[20px] font-medium tabular-nums text-txt-hi">{r.rank}</td>
                      <td className="max-w-[220px] px-s3 py-s3">
                        <p className="truncate font-prose text-[15px] font-medium text-txt-hi">
                          {r.repo_name ?? "Untitled repository"}
                        </p>
                        <p className="truncate font-data text-[11px] uppercase tracking-[0.1em] text-txt-lo">
                          {r.participant_name}
                        </p>
                      </td>
                      <td className="px-s3 py-s3">
                        <div className="w-[140px]">
                          <Verdict
                            label="Overall"
                            score={report?.scores.overall ?? 0}
                            evidence={pairEvidence(report?.strengths)}
                            derivation={report?.degraded ? "fallback" : "ai"}
                            size="compact"
                          />
                        </div>
                      </td>
                      {criteria.map((c) => {
                        const entry = byCriterion.get(c.name);
                        return (
                          <td key={c.id} className="px-s3 py-s3">
                            <div className="w-[140px]">
                              <Verdict
                                label={c.name}
                                score={entry?.score ?? 0}
                                evidence={pairEvidence(entry?.top_evidence)}
                                derivation={entry?.derivation ?? "fallback"}
                                size="compact"
                              />
                            </div>
                          </td>
                        );
                      })}
                      <td className="px-s3 py-s3">
                        {r.percentile !== null && (
                          <span className="rounded-chip border border-rule-strong px-s2 py-s1 font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
                            {percentileLabel(r.percentile)}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </AdminShell>
  );
}
