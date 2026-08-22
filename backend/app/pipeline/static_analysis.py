"""Stage 3: static analysis orchestration.

Every analyzer runs behind this one entrypoint, which never propagates an
exception — a failed analyzer contributes nulls and a note (`analyzer_notes`),
never a crashed pipeline (per the phase's own constraint and P3). Each
sub-report carries a non-empty, human-readable `evidence` string even when
the underlying signal is empty (e.g. a non-Python repo), because this report
is the fallback scorer's only input when the AI layer is unavailable.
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
    """The complete, evidence-backed static-analysis output for one repository."""

    complexity: ComplexityReport
    docstrings: DocstringReport
    heuristics: HeuristicReport
    structure: StructureReport
    secrets: SecretsReport
    semgrep: SemgrepReport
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
    """Run every analyzer and assemble the combined report. Synchronous, like the Stage-2 functions in `file_processor.py`."""
    notes: list[str] = []

    complexity = _safe("complexity", notes, analyze_complexity, files, threshold=settings.complexity_threshold)
    if complexity is None:
        complexity = ComplexityReport(functions_analyzed=0, over_threshold_count=0, evidence="Complexity analysis failed.")

    docstrings = _safe("docstrings", notes, analyze_docstrings, files)
    if docstrings is None:
        docstrings = DocstringReport(definitions_total=0, definitions_documented=0, evidence="Docstring analysis failed.")

    heuristics = _safe("heuristics", notes, analyze_heuristics, files)
    if heuristics is None:
        heuristics = HeuristicReport(files_analyzed=0, evidence="Heuristic analysis failed.")

    structure = _safe("structure", notes, analyze_structure, files, readme_score=readme_score)
    if structure is None:
        structure = StructureReport(
            has_tests_dir=False, has_ci_config=False, has_dockerfile=False, has_env_example=False,
            has_gitignore=False, has_license=False, readme_score=readme_score,
            evidence="Structure analysis failed.",
        )

    secrets = _safe("secrets", notes, analyze_secrets, files)
    if secrets is None:
        secrets = SecretsReport(findings_count=0, findings=[], evidence="Secrets scan failed.")

    semgrep = _safe(
        "semgrep",
        notes,
        analyze_semgrep,
        enabled=settings.enable_semgrep,
        files=files,
        rules_dir=settings.semgrep_rules_dir,
        timeout_seconds=settings.semgrep_timeout_seconds,
    )
    if semgrep is None:
        semgrep = SemgrepReport(enabled=settings.enable_semgrep, evidence="Semgrep analyzer failed.")

    return StaticAnalysisReport(
        complexity=complexity, docstrings=docstrings, heuristics=heuristics,
        structure=structure, secrets=secrets, semgrep=semgrep, analyzer_notes=notes,
    )
