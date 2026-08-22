import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const NO_EVIDENCE_FALLBACK = "No evidence recorded for this criterion.";

/**
 * Coerces any evidence array to `Verdict`'s required 2-tuple. In practice the
 * backend always emits exactly 2 (`03-DESIGN-SYSTEM.md` §4's HARD RULE — a
 * shortfall is an aggregator bug, never fixed here), but every render path
 * still assumes null (CLAUDE.md §8): a 0- or 1-length array must never throw.
 */
export function pairEvidence(items: readonly string[] | null | undefined): [string, string] {
  const safe = items ?? [];
  return [safe[0] ?? NO_EVIDENCE_FALLBACK, safe[1] ?? safe[0] ?? NO_EVIDENCE_FALLBACK];
}
