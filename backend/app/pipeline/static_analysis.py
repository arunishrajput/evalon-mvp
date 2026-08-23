"""Stage 3: static analysis orchestration.

Every analyzer runs behind this one entrypoint, which never propagates an
exception — a failed analyzer contributes `None` and a note (`analyzer_notes`),
never a crashed pipeline (per the phase's own constraint and P3). A `None`
section is a genuinely absent result, distinct from an analyzer that ran and
legitimately found nothing (e.g. a non-Python repo's complexity report) —
conflating the two used to make `scoring.aggregator.static_fallback_score`
silently score a crashed analyzer's component as a perfect 100/100 (I2/I3
violation). Callers of any field on this report — the deterministic fallback
formula and every agent prompt template — must handle `None` explicitly.
"""

from __future__ import annotations

import structlog
from pydantic import BaseModel

from app.config import Settings
from app.pipeline.analyzers.complexity import ComplexityReport, DocstringReport, analyze_complexity, analyze_docstrings
from app.pipeline.analyzers.heuristics import HeuristicReport, analyze_heuristics
from app.pipeline.analyzers.secrets import SecretsReport, analyze_secrets
from app.pipeline.analyzers.semgrep_runner import SemgrepReport, analyze_semgrep
from app.pipeline.analyzers.structure import StructureReport, analyze_structure
from app.pipeline.ingestion import FileEntry

logger = structlog.get_logger("evalon")


class StaticAnalysisReport(BaseModel):
    """The complete, evidence-backed static-analysis output for one repository.

    Each section is `None` if — and only if — that analyzer raised and was
    skipped by `_safe()`; a legitimately-run analyzer that found nothing
    (e.g. complexity on a non-Python repo) always returns a populated report
    with a zero count and an explanatory `evidence` string, never `None`.
    """

    complexity: ComplexityReport | None
    docstrings: DocstringReport | None
    heuristics: HeuristicReport | None
    structure: StructureReport | None
    secrets: SecretsReport | None
    semgrep: SemgrepReport | None
    analyzer_notes: list[str] = []


def _safe(name: str, notes: list[str], fn, *args, **kwargs):
    """Run one analyzer; on any exception, log it and append a note instead of raising."""
    try:
        return fn(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001 - analyzer resilience boundary, see module docstring
        logger.warning("static_analyzer_failed", analyzer=name, error=str(exc))
        notes.append(f"{name} analyzer failed and was skipped: {exc}")
        return None


def run_static_analysis(files: list[FileEntry], *, readme_score: int, settings: Settings) -> StaticAnalysisReport:
    """Run every analyzer and assemble the combined report. Synchronous, like the Stage-2 functions in `file_processor.py`.

    A failed analyzer's section is left `None` (see `StaticAnalysisReport`
    docstring) rather than backfilled with a zero-value stand-in — a
    zero-value report is indistinguishable from "ran cleanly, found
    nothing" to any downstream consumer, most importantly the deterministic
    fallback formula.
    """
    notes: list[str] = []

    complexity = _safe("complexity", notes, analyze_complexity, files, threshold=settings.complexity_threshold)
    docstrings = _safe("docstrings", notes, analyze_docstrings, files)
    heuristics = _safe("heuristics", notes, analyze_heuristics, files)
    structure = _safe("structure", notes, analyze_structure, files, readme_score=readme_score)
    secrets = _safe("secrets", notes, analyze_secrets, files)
    semgrep = _safe(
        "semgrep",
        notes,
        analyze_semgrep,
        enabled=settings.enable_semgrep,
        files=files,
        rules_dir=settings.semgrep_rules_dir,
        timeout_seconds=settings.semgrep_timeout_seconds,
    )

    return StaticAnalysisReport(
        complexity=complexity, docstrings=docstrings, heuristics=heuristics,
        structure=structure, secrets=secrets, semgrep=semgrep, analyzer_notes=notes,
    )
