"""Python-only: radon cyclomatic complexity + maintainability index, ast docstring coverage."""

from __future__ import annotations

import ast

from pydantic import BaseModel
from radon.complexity import cc_visit
from radon.metrics import mi_visit
from radon.visitors import Function

from app.pipeline.ingestion import FileEntry


class ComplexityReport(BaseModel):
    """Radon-derived complexity and maintainability signal, Python files only."""

    functions_analyzed: int
    over_threshold_count: int
    worst_function: str | None = None
    worst_complexity: int | None = None
    average_complexity: float | None = None
    maintainability_index: float | None = None
    evidence: str


class DocstringReport(BaseModel):
    """ast-derived docstring coverage across functions and classes, Python files only."""

    definitions_total: int
    definitions_documented: int
    docstring_ratio: float | None = None
    evidence: str


def _read_text(path, max_bytes: int = 500_000) -> str | None:
    try:
        data = path.read_bytes()[:max_bytes]
    except OSError:
        return None
    return data.decode("utf-8", errors="ignore")


def analyze_complexity(files: list[FileEntry], *, threshold: int) -> ComplexityReport:
    """Aggregate radon `cc`/`mi` across every Python file. Never raises."""
    python_files = [f for f in files if f.relative_path.suffix == ".py"]
    complexities: list[tuple[str, int, str]] = []
    mi_scores: list[float] = []

    for entry in python_files:
        text = _read_text(entry.absolute_path)
        if not text:
            continue
        try:
            blocks = cc_visit(text)
        except (SyntaxError, ValueError, RecursionError):
            continue
        for block in blocks:
            if isinstance(block, Function):
                complexities.append((block.name, block.complexity, str(entry.relative_path)))
        try:
            mi_scores.append(mi_visit(text, True))
        except (SyntaxError, ValueError, RecursionError):
            pass

    if not complexities:
        return ComplexityReport(
            functions_analyzed=0,
            over_threshold_count=0,
            evidence="No Python functions found; complexity analysis is not applicable to this repository.",
        )

    over_threshold = [c for c in complexities if c[1] > threshold]
    worst_name, worst_complexity, worst_file = max(complexities, key=lambda c: c[1])
    average_complexity = sum(c[1] for c in complexities) / len(complexities)
    maintainability_index = sum(mi_scores) / len(mi_scores) if mi_scores else None

    evidence = (
        f"{len(over_threshold)} function(s) exceed cyclomatic complexity {threshold} "
        f"out of {len(complexities)} analyzed (worst: {worst_name} in {worst_file}, complexity {worst_complexity})."
    )
    if maintainability_index is not None:
        evidence += f" Average maintainability index: {maintainability_index:.1f}."

    return ComplexityReport(
        functions_analyzed=len(complexities),
        over_threshold_count=len(over_threshold),
        worst_function=worst_name,
        worst_complexity=worst_complexity,
        average_complexity=round(average_complexity, 2),
        maintainability_index=round(maintainability_index, 2) if maintainability_index is not None else None,
        evidence=evidence,
    )


def _count_definitions(tree: ast.Module) -> tuple[int, int]:
    total = 0
    documented = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            total += 1
            if ast.get_docstring(node):
                documented += 1
    return total, documented


def analyze_docstrings(files: list[FileEntry]) -> DocstringReport:
    """Ratio of documented functions/classes to total, across every Python file. Never raises."""
    python_files = [f for f in files if f.relative_path.suffix == ".py"]
    total = 0
    documented = 0

    for entry in python_files:
        text = _read_text(entry.absolute_path)
        if not text:
            continue
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError):
            continue
        file_total, file_documented = _count_definitions(tree)
        total += file_total
        documented += file_documented

    if total == 0:
        return DocstringReport(
            definitions_total=0,
            definitions_documented=0,
            evidence="No Python functions or classes found; docstring coverage is not applicable to this repository.",
        )

    ratio = documented / total
    return DocstringReport(
        definitions_total=total,
        definitions_documented=documented,
        docstring_ratio=round(ratio, 3),
        evidence=f"{documented}/{total} functions and classes have docstrings ({ratio:.0%} coverage).",
    )
