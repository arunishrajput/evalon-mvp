# Phase 7 — Static analysis + RepoContext

**Completed:** 2026-08-22 · **Clock:** H14 · **Tag:** `demo-safe-7`

## What was built

`app/pipeline/static_analysis.py` — the `run_static_analysis` orchestrator, which never propagates an exception (a per-analyzer `_safe()` wrapper contributes nulls + an `analyzer_notes` entry on any single analyzer failure). Five analyzers under `app/pipeline/analyzers/`: `complexity.py` (radon + `ast` docstrings, Python only), `heuristics.py` (cross-language file/function length, nesting, comment ratio, TODO density, error-handling ratio), `structure.py` (tests/CI/Dockerfile/`.gitignore`/LICENSE/README-score presence), `secrets.py` (regex secret scanner, placeholder-value filter), `semgrep_runner.py` (stub, gated off by default). `app/pipeline/context_builder.py` — `RepoContext`/`CodeSample`, sampling the top 5 non-test files by size with a hard 2048-token prompt budget. `backend/tests/fixtures/sample_repo/`, a deliberately messy fixture, plus 24 new tests.

## Architectural decisions made

Split the implementation into a private `analyzers/` subpackage (beyond the phase's literal two-file scope line) to respect the 300-line file / 50-line function caps — `static_analysis.py` stays the single public orchestrator. `run_static_analysis` and every analyzer are synchronous, called directly (not `asyncio.to_thread`-wrapped) — demo repos are capped small, matching Phase 6's own `file_processor.py` precedent.

## Deviations from plan and why

Did not add the `semgrep` pip dependency — implemented the gate/hook structurally (`settings.enable_semgrep`, default `False`) but left `analyze_semgrep` a labelled stub, since real semgrep needs a binary, vendored rules, and network-free operation, and is explicitly cut-ladder item 5. `_safe()`'s catch is a broad `except Exception`, not a narrow list — analyzer input is hostile, arbitrary repository content with no exhaustive exception list possible; matches `07-SPEC-ORIGINAL.md`'s own precedent for this exact kind of unpredictable-failure boundary.

## Known issues / technical debt introduced

`semgrep_runner.py`'s `analyze_semgrep` is a labelled stub — turning it on later is a config + one dependency change, documented in `backend/rules/README.md`.

## Testing results

```
$ pytest tests/test_pipeline/ -v
55 passed (24 new)
$ pytest -v   # full suite, Phase 3-7
79 passed
```
A real submission of `psf/requests` produced a full `StaticAnalysisReport`: radon found 638 functions, 13 over complexity 10 (worst: `_encode_files`, complexity 21); docstring ratio 36%; 81 try blocks vs 145 risky call sites; structure found tests/CI/LICENSE present, no Dockerfile; secrets scanner correctly flagged 4 real PEM test-certificate files. All 6 sub-reports' evidence fields confirmed non-empty. An AST-based length check over `app/pipeline/` found and fixed one 58-line function; re-checked clean.

## What to build next

Phase 8 (agents + graph + resilience) is the next status transition (`analyzing` → `evaluating`) — it re-derives `RepoContext` fresh from the still-on-disk clone rather than reading anything persisted, since nothing persists `StaticAnalysisReport` between jobs by design. `StaticAnalysisReport`'s fields map directly onto the fallback-scoring formula's five components — Phase 9's aggregator should read them directly.
