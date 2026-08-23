"use client";

import * as React from "react";
import { motion, MotionConfig, type Variants } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/degradation/EmptyState";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Criterion } from "@/lib/types";

const AGENT_OPTIONS: { value: string; label: string }[] = [
  { value: "repo_understanding", label: "Repository understanding" },
  { value: "code_quality", label: "Code quality" },
  { value: "innovation", label: "Innovation" },
  { value: "", label: "None — static analysis only" },
];

const DEFAULT_ROWS: DraftCriterion[] = [
  { name: "Repository Understanding", description: "", weightPct: 25, agentId: "repo_understanding" },
  { name: "Code Quality", description: "", weightPct: 40, agentId: "code_quality" },
  { name: "Innovation", description: "", weightPct: 35, agentId: "innovation" },
];

interface DraftCriterion {
  name: string;
  description: string;
  weightPct: number;
  agentId: string;
}

function fromCriteria(criteria: Criterion[]): DraftCriterion[] {
  if (criteria.length === 0) return DEFAULT_ROWS.map((row) => ({ ...row }));
  return criteria.map((c) => ({
    name: c.name,
    description: c.description ?? "",
    weightPct: Math.round(c.weight * 1000) / 10,
    agentId: c.agent_id ?? "",
  }));
}

const rowContainer: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.05 } },
};

const rowItem: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.3, ease: [0.2, 0.8, 0.2, 1] } },
};

function duplicateAgentIds(rows: DraftCriterion[]): Set<string> {
  const seen = new Map<string, number>();
  for (const row of rows) {
    if (!row.agentId) continue;
    seen.set(row.agentId, (seen.get(row.agentId) ?? 0) + 1);
  }
  return new Set([...seen.entries()].filter(([, count]) => count > 1).map(([id]) => id));
}

export function CriteriaEditor({
  hackathonId,
  criteria,
  locked,
  onSaved,
}: {
  hackathonId: string;
  criteria: Criterion[];
  /** Editing replaces criteria wholesale, which cascades away existing agent results — only safe pre-launch. */
  locked: boolean;
  onSaved: () => void;
}) {
  const [rows, setRows] = React.useState<DraftCriterion[]>(() => fromCriteria(criteria));
  const [error, setError] = React.useState<string | null>(null);
  const [saving, setSaving] = React.useState(false);
  const [saved, setSaved] = React.useState(false);

  React.useEffect(() => {
    setRows(fromCriteria(criteria));
  }, [criteria]);

  const sumPct = rows.reduce((total, row) => total + (Number.isFinite(row.weightPct) ? row.weightPct : 0), 0);
  const sumOk = Math.abs(sumPct - 100) <= 0.1;
  const dupes = duplicateAgentIds(rows);
  const canSave = !locked && rows.length > 0 && sumOk && dupes.size === 0 && rows.every((r) => r.name.trim());

  const updateRow = (index: number, patch: Partial<DraftCriterion>) => {
    setSaved(false);
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  };

  const addRow = () => {
    setSaved(false);
    setRows((prev) => [...prev, { name: "", description: "", weightPct: 0, agentId: "" }]);
  };

  const removeRow = (index: number) => {
    setSaved(false);
    setRows((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSave = async () => {
    setError(null);
    setSaving(true);
    try {
      await api.put(`/api/v1/hackathons/${hackathonId}/criteria`, {
        criteria: rows.map((row, index) => ({
          name: row.name.trim(),
          description: row.description.trim() || null,
          weight: Math.round(row.weightPct * 10) / 1000,
          agent_id: row.agentId || null,
          display_order: index,
        })),
      });
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
    } finally {
      setSaving(false);
    }
  };

  if (locked) {
    return (
      <ul className="mt-s3 flex flex-col gap-s2">
        {criteria.map((c) => (
          <li
            key={c.id}
            className="flex items-center justify-between gap-s3 rounded-card border border-rule bg-ink-50 px-s3 py-s2"
          >
            <div className="min-w-0">
              <p className="truncate font-prose text-[13px] text-txt-hi">{c.name}</p>
              {c.description && <p className="truncate font-prose text-[12px] text-txt-lo">{c.description}</p>}
            </div>
            <span className="shrink-0 font-data text-[13px] tabular-nums text-txt-mid">
              {(c.weight * 100).toFixed(0)}%
            </span>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <MotionConfig reducedMotion="user">
    <div className="mt-s3">
      <motion.div variants={rowContainer} initial="hidden" animate="show" className="flex flex-col gap-s3">
        {rows.map((row, index) => {
          const dup = row.agentId && dupes.has(row.agentId);
          return (
            <motion.div
              key={index}
              variants={rowItem}
              className="rounded-card border border-rule bg-ink-50 p-s3 transition-colors duration-fast ease-evalon hover:border-rule-strong"
            >
              <div className="grid grid-cols-1 gap-s3 sm:grid-cols-[2fr_1fr_1.4fr_auto]">
                <div className="flex flex-col gap-s1">
                  <Label htmlFor={`crit-name-${index}`}>Name</Label>
                  <Input
                    id={`crit-name-${index}`}
                    value={row.name}
                    onChange={(e) => updateRow(index, { name: e.target.value })}
                    placeholder="Code Quality"
                  />
                </div>
                <div className="flex flex-col gap-s1">
                  <Label htmlFor={`crit-weight-${index}`}>Weight %</Label>
                  <Input
                    id={`crit-weight-${index}`}
                    type="number"
                    min={0}
                    max={100}
                    step={0.1}
                    value={row.weightPct}
                    onChange={(e) => updateRow(index, { weightPct: Number(e.target.value) })}
                  />
                </div>
                <div className="flex flex-col gap-s1">
                  <Label htmlFor={`crit-agent-${index}`}>Scored by</Label>
                  <select
                    id={`crit-agent-${index}`}
                    value={row.agentId}
                    onChange={(e) => updateRow(index, { agentId: e.target.value })}
                    className={cn(
                      "h-10 rounded-card border bg-ink-50 px-s2 font-prose text-[13px] text-txt-hi",
                      dup ? "border-fail" : "border-rule",
                    )}
                  >
                    {AGENT_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex items-end">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => removeRow(index)}
                    disabled={rows.length <= 1}
                  >
                    Remove
                  </Button>
                </div>
              </div>
              {dup && (
                <p className="mt-s2 font-prose text-[12px] text-fail">
                  Another criterion already uses this agent — only one criterion per agent gets an AI-derived score.
                </p>
              )}
              <div className="mt-s2 flex flex-col gap-s1">
                <Label htmlFor={`crit-desc-${index}`}>Description (optional)</Label>
                <Input
                  id={`crit-desc-${index}`}
                  value={row.description}
                  onChange={(e) => updateRow(index, { description: e.target.value })}
                  placeholder="What judges should look for"
                />
              </div>
            </motion.div>
          );
        })}
      </motion.div>

      <div className="mt-s3 flex flex-wrap items-center justify-between gap-s3">
        <Button type="button" variant="outline" size="sm" onClick={addRow}>
          Add criterion
        </Button>
        <span className={cn("font-data text-[13px] tabular-nums", sumOk ? "text-ok" : "text-fail")}>
          Total: {sumPct.toFixed(1)}%{!sumOk && " — must equal 100%"}
        </span>
      </div>

      <div className="mt-s2 h-1 w-full overflow-hidden rounded-full bg-rule">
        <div
          className={cn("h-full transition-all duration-base ease-evalon", sumOk ? "bg-ok" : "bg-aurora")}
          style={{ width: `${Math.min(100, sumPct)}%` }}
        />
      </div>

      {error && (
        <div className="mt-s3">
          <EmptyState title="Couldn't save criteria" message={error} tone="fail" />
        </div>
      )}

      <div className="mt-s3 flex items-center gap-s3">
        <Button type="button" onClick={handleSave} disabled={!canSave || saving}>
          {saving ? "Saving…" : "Save criteria"}
        </Button>
        {saved && <span className="font-data text-[11px] uppercase tracking-[0.14em] text-ok">Saved</span>}
      </div>
    </div>
    </MotionConfig>
  );
}
