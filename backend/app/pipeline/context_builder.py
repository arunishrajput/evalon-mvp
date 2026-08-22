"""`RepoContext` assembly — the final bundle handed to Phase 8's agents.

Code sampling never loads a whole file into memory: each candidate is read
line-by-line up to `settings.max_sample_lines`, then the combined sample set
is hard-truncated to fit `settings.prompt_budget_tokens` (approximated at 4
characters/token — no tokenizer dependency for a budget check this coarse).
"""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel

from app.config import Settings
from app.pipeline.file_processor import _EXTENSION_LANGUAGE
from app.pipeline.ingestion import FileEntry
from app.pipeline.static_analysis import StaticAnalysisReport

_CHARS_PER_TOKEN = 4
_TEST_PATH_MARKERS = {"tests", "test", "__tests__", "spec"}
_TEST_FILENAME_RE = re.compile(r"(^test_|_test\.\w+$|\.test\.\w+$|\.spec\.\w+$)", re.IGNORECASE)


class CodeSample(BaseModel):
    """One representative source file, possibly truncated to fit the prompt budget."""

    relative_path: str
    language: str | None
    content: str
    line_count: int
    truncated: bool


class RepoContext(BaseModel):
    """Everything Phase 8's agents need to evaluate a submission, in one bundle."""

    file_tree_summary: dict
    language_breakdown: dict
    dependencies: list[str]
    tech_stack: list[str]
    project_type: str | None
    readme_content: str | None
    static_analysis: StaticAnalysisReport
    code_samples: list[CodeSample]


def _is_test_file(entry: FileEntry) -> bool:
    parts = {p.lower() for p in entry.relative_path.parts[:-1]}
    if parts & _TEST_PATH_MARKERS:
        return True
    return bool(_TEST_FILENAME_RE.search(entry.relative_path.name))


def _select_sample_candidates(files: list[FileEntry], *, max_samples: int) -> list[FileEntry]:
    candidates = [
        f for f in files
        if f.relative_path.suffix.lower() in _EXTENSION_LANGUAGE and not _is_test_file(f)
    ]
    candidates.sort(key=lambda f: f.size_bytes, reverse=True)
    return candidates[:max_samples]


def _read_capped(path: Path, max_lines: int) -> tuple[str, int, bool]:
    """Stream up to `max_lines` from `path`. Never reads the whole file into memory."""
    lines: list[str] = []
    truncated = False
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            for i, line in enumerate(fh):
                if i >= max_lines:
                    truncated = True
                    break
                lines.append(line)
    except OSError:
        return "", 0, False
    return "".join(lines), len(lines), truncated


def _build_code_samples(files: list[FileEntry], *, settings: Settings) -> list[CodeSample]:
    candidates = _select_sample_candidates(files, max_samples=settings.max_code_samples)
    budget_chars = settings.prompt_budget_tokens * _CHARS_PER_TOKEN
    samples: list[CodeSample] = []

    for entry in candidates:
        if budget_chars <= 0:
            break
        content, line_count, truncated = _read_capped(entry.absolute_path, settings.max_sample_lines)
        if not content:
            continue
        if len(content) > budget_chars:
            content = content[:budget_chars].rsplit("\n", 1)[0]
            truncated = True
        budget_chars -= len(content)
        samples.append(CodeSample(
            relative_path=str(entry.relative_path),
            language=_EXTENSION_LANGUAGE.get(entry.relative_path.suffix.lower()),
            content=content,
            line_count=content.count("\n") + (1 if content and not content.endswith("\n") else 0),
            truncated=truncated,
        ))

    return samples


def build_repo_context(
    files: list[FileEntry],
    *,
    file_tree_summary: dict,
    language_breakdown: dict,
    dependencies: list[str],
    tech_stack: list[str],
    project_type: str | None,
    readme_content: str | None,
    static_analysis: StaticAnalysisReport,
    settings: Settings,
) -> RepoContext:
    """Assemble the final `RepoContext` from already-computed Stage 2/3 pieces plus fresh code sampling."""
    return RepoContext(
        file_tree_summary=file_tree_summary,
        language_breakdown=language_breakdown,
        dependencies=dependencies,
        tech_stack=tech_stack,
        project_type=project_type,
        readme_content=readme_content,
        static_analysis=static_analysis,
        code_samples=_build_code_samples(files, settings=settings),
    )
