# ADR-005: Static-analysis-grounded scoring

**Status:** Accepted

## Context

The single most important design question in Evalon isn't a technology choice — it's what a "score" is allowed to be. An LLM can trivially be asked to "rate this code 0-100" and will produce a plausible-looking number. That number is not trustworthy: it isn't reproducible, it can't be audited, and a participant who disputes it has nothing concrete to argue against. This is the product's core thesis, stated in CLAUDE.md: **every score must trace to specific evidence observed in the repository.**

## Decision

**Deterministic tools measure; AI explains, never invents a number.** Concretely:

1. Five static analyzers (radon-based complexity/maintainability, `ast`-based docstring coverage, cross-language structural heuristics, repo-structure checks, a secrets scanner, plus an optional semgrep pass) run against every submission and produce **structured, quantified output** — function counts, ratios, thresholds crossed, not prose.
2. Each LLM agent receives that structured output (never raw, unanalyzed source code as its primary signal) and produces a score **and a non-empty evidence array** citing specific findings from the analysis.
3. If an agent abstains for any reason, its criterion score is computed by a **fully deterministic formula** over the same static-analysis fields — never left blank, never defaulted to a guess.
4. `criterion_score_from_agent()` raises if ever called with empty evidence; `aggregate_evaluation()` checks first and routes to the deterministic fallback instead. An evidence-less score can structurally never reach a participant.

## Consequences

**Positive:**
- Every number a participant sees is defensible. "12 functions exceed cyclomatic complexity 10" is a fact about the repository, verifiable by re-running the same open-source tool (`radon`) against the same code — not the LLM's opinion.
- Reproducibility: re-running static analysis against the same repository state produces the same numbers every time. Only the AI's *interpretation* of those numbers (scoring, phrasing, strengths/weaknesses framing) can vary between runs; the underlying evidence cannot.
- Graceful degradation falls out of this almost for free: because a criterion's score is always computable from static analysis alone, an abstained agent never blocks the pipeline or forces a null score — invariant I3 is a direct architectural consequence of this decision, not a separate feature bolted on.
- Disputes are answerable. An organizer facing a participant complaint about a low score can point at the specific evidence array, not defend an LLM's unexplainable gut call.

**Negative:**
- The LLM agents' actual creative contribution is narrower than a "just ask the model to rate this" design — they interpret and explain pre-computed signals rather than freely assessing the code however they judge best. A genuinely novel or unconventional piece of good engineering that doesn't trip any of the five analyzers' signals (a clever architecture with low complexity and few "risky call sites," say) gets less credit under this design than a more literal-minded holistic read might give it.
- Static analysis has real blind spots this scoring approach inherits: it can't assess correctness, can't run the actual code, can't judge whether an abstraction is the *right* one versus merely a low-complexity one. "Passes every static metric" and "good software" are correlated, not identical.
- Building and maintaining five analyzers (plus the deterministic fallback formula that has to track the same signal space) is real, ongoing engineering surface — more than the alternative of one prompt asking an LLM to "rate this repo," which would have been far cheaper to build initially, at the cost of every trustworthiness property above.
