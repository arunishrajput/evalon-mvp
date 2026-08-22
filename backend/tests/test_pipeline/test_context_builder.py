"""Tests for `RepoContext` assembly: sample selection, streaming truncation, token budget."""

from __future__ import annotations

from pathlib import Path

from app.config import Settings, get_settings
from app.pipeline.context_builder import build_repo_context
from app.pipeline.ingestion import FileEntry
from app.pipeline.static_analysis import run_static_analysis


def _entry(root: Path, relative: str, content: str) -> FileEntry:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return FileEntry(relative_path=Path(relative), absolute_path=path, size_bytes=len(content.encode()))


def _empty_static_report(settings: Settings):
    return run_static_analysis([], readme_score=0, settings=settings)


def test_build_repo_context_excludes_test_files_and_ranks_by_size(tmp_path: Path) -> None:
    files = [
        _entry(tmp_path, "tests/test_app.py", "x" * 500),
        _entry(tmp_path, "small.py", "a = 1\n"),
        _entry(tmp_path, "big.py", "x = 1\n" * 50),
    ]
    settings = get_settings()
    context = build_repo_context(
        files, file_tree_summary={}, language_breakdown={}, dependencies=[], tech_stack=[],
        project_type=None, readme_content=None, static_analysis=_empty_static_report(settings), settings=settings,
    )
    paths = [s.relative_path for s in context.code_samples]
    assert "tests/test_app.py" not in paths
    assert paths[0] == "big.py"


def test_code_sample_streams_and_truncates_at_max_lines(tmp_path: Path) -> None:
    content = "\n".join(f"line {i}" for i in range(20)) + "\n"
    files = [_entry(tmp_path, "app.py", content)]
    settings = Settings(max_code_samples=5, max_sample_lines=3, prompt_budget_tokens=2048)
    context = build_repo_context(
        files, file_tree_summary={}, language_breakdown={}, dependencies=[], tech_stack=[],
        project_type=None, readme_content=None, static_analysis=_empty_static_report(settings), settings=settings,
    )
    assert len(context.code_samples) == 1
    sample = context.code_samples[0]
    assert sample.line_count == 3
    assert sample.truncated is True


def test_code_samples_respect_combined_token_budget(tmp_path: Path) -> None:
    files = [
        _entry(tmp_path, "a.py", "x" * 100 + "\n"),
        _entry(tmp_path, "b.py", "y" * 100 + "\n"),
    ]
    settings = Settings(max_code_samples=5, max_sample_lines=500, prompt_budget_tokens=10)
    context = build_repo_context(
        files, file_tree_summary={}, language_breakdown={}, dependencies=[], tech_stack=[],
        project_type=None, readme_content=None, static_analysis=_empty_static_report(settings), settings=settings,
    )
    total_chars = sum(len(s.content) for s in context.code_samples)
    assert total_chars <= 10 * 4


def test_build_repo_context_with_no_source_files() -> None:
    settings = get_settings()
    context = build_repo_context(
        [], file_tree_summary={}, language_breakdown={}, dependencies=[], tech_stack=[],
        project_type=None, readme_content=None, static_analysis=_empty_static_report(settings), settings=settings,
    )
    assert context.code_samples == []
