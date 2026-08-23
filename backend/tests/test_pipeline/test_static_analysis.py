"""Tests for stage 3: every analyzer, the resilient orchestrator, and the fixture repo."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import get_settings
from app.pipeline import static_analysis
from app.pipeline.analyzers.complexity import analyze_complexity, analyze_docstrings
from app.pipeline.analyzers.heuristics import analyze_heuristics
from app.pipeline.analyzers.secrets import analyze_secrets
from app.pipeline.analyzers.semgrep_runner import analyze_semgrep
from app.pipeline.analyzers.structure import analyze_structure
from app.pipeline.ingestion import FileEntry, walk_and_enforce_caps
from app.pipeline.static_analysis import run_static_analysis

_FIXTURE_REPO = Path(__file__).parent.parent / "fixtures" / "sample_repo"


def _entry(root: Path, relative: str, content: str) -> FileEntry:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return FileEntry(relative_path=Path(relative), absolute_path=path, size_bytes=len(content.encode()))


def _walk_fixture() -> list[FileEntry]:
    result = walk_and_enforce_caps(
        _FIXTURE_REPO, max_size_bytes=10_000_000, max_files=1000, max_binary_file_bytes=1_000_000
    )
    return result.files


# --- complexity -----------------------------------------------------------


def test_analyze_complexity_flags_function_over_threshold(tmp_path: Path) -> None:
    code = "\n".join(
        ["def f(a):"]
        + [f"    if a == {i}:\n        return {i}" for i in range(15)]
        + ["    return -1"]
    )
    files = [_entry(tmp_path, "app.py", code)]
    report = analyze_complexity(files, threshold=10)
    assert report.over_threshold_count == 1
    assert report.worst_function == "f"
    assert report.evidence


def test_analyze_complexity_no_python_files() -> None:
    report = analyze_complexity([], threshold=10)
    assert report.functions_analyzed == 0
    assert report.evidence


def test_analyze_complexity_skips_unparseable_file(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "broken.py", "def f(:\n  this is not python")]
    report = analyze_complexity(files, threshold=10)
    assert report.functions_analyzed == 0
    assert report.evidence


# --- docstrings -------------------------------------------------------------


def test_analyze_docstrings_ratio(tmp_path: Path) -> None:
    code = 'def documented():\n    """Has one."""\n    return 1\n\n\ndef undocumented():\n    return 2\n'
    files = [_entry(tmp_path, "app.py", code)]
    report = analyze_docstrings(files)
    assert report.definitions_total == 2
    assert report.definitions_documented == 1
    assert report.docstring_ratio == 0.5
    assert report.evidence


def test_analyze_docstrings_no_definitions() -> None:
    report = analyze_docstrings([])
    assert report.docstring_ratio is None
    assert report.evidence


# --- heuristics ---------------------------------------------------------


def test_analyze_heuristics_detects_todo_and_try(tmp_path: Path) -> None:
    code = "// TODO: fix this\nfunction risky() {\n  try {\n    fetch(url);\n  } catch (e) {}\n}\n"
    files = [_entry(tmp_path, "app.js", code)]
    report = analyze_heuristics(files)
    assert report.todo_count == 1
    assert report.try_block_count == 1
    assert report.risky_call_site_count >= 1
    assert report.evidence


def test_analyze_heuristics_no_source_files() -> None:
    report = analyze_heuristics([])
    assert report.files_analyzed == 0
    assert report.evidence


def test_analyze_heuristics_detects_arrow_functions(tmp_path: Path) -> None:
    """Arrow functions (`const foo = () => {...}`) are the majority function
    form in modern JS/TS/React — the most common hackathon frontend — and
    were previously invisible to the length heuristic entirely."""
    code = (
        "const short = () => {\n  return 1;\n};\n\n"
        "const longer = (a, b) => {\n  const x = a + b;\n  const y = x * 2;\n  return y;\n};\n"
    )
    files = [_entry(tmp_path, "app.tsx", code)]
    report = analyze_heuristics(files)
    assert report.avg_function_length is not None
    assert report.avg_function_length > 0


def test_analyze_heuristics_function_length_stops_at_real_closing_brace(tmp_path: Path) -> None:
    """A function's length must be measured to its own closing brace, not to
    the next function's start line — otherwise a nested function truncates
    the outer function's measured length."""
    code = (
        "function outer() {\n"
        "  function inner() {\n"
        "    return 1;\n"
        "  }\n"
        "  return inner() + 1;\n"
        "}\n"
    )
    files = [_entry(tmp_path, "app.js", code)]
    report = analyze_heuristics(files)
    # outer() spans all 6 lines; if length were measured as "distance to the
    # next function start" it would be truncated to 2 lines (outer's start
    # to inner's start) instead.
    assert report.max_file_length == 6
    assert report.avg_function_length is not None
    assert report.avg_function_length > 2


# --- structure ------------------------------------------------------------


def test_analyze_structure_all_present(tmp_path: Path) -> None:
    files = [
        _entry(tmp_path, "tests/test_app.py", "x"),
        _entry(tmp_path, ".github/workflows/ci.yml", "x"),
        _entry(tmp_path, "Dockerfile", "x"),
        _entry(tmp_path, ".env.example", "x"),
        _entry(tmp_path, ".gitignore", "node_modules\n__pycache__\n.env\nvenv\n*.pyc\ndist\nbuild\n.DS_Store\n"),
        _entry(tmp_path, "LICENSE", "MIT"),
    ]
    report = analyze_structure(files, readme_score=80)
    assert report.has_tests_dir is True
    assert report.has_ci_config is True
    assert report.has_dockerfile is True
    assert report.has_env_example is True
    assert report.has_gitignore is True
    assert report.gitignore_quality_pct == 100
    assert report.has_license is True
    assert report.readme_score == 80
    assert report.evidence


def test_analyze_structure_all_missing() -> None:
    report = analyze_structure([], readme_score=0)
    assert report.has_tests_dir is False
    assert report.has_ci_config is False
    assert report.has_dockerfile is False
    assert report.has_gitignore is False
    assert report.has_license is False
    assert report.evidence


# --- secrets ----------------------------------------------------------------


def test_analyze_secrets_detects_aws_key(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "config.py", 'KEY = "AKIAABCDEFGHIJ123456"\n')]
    report = analyze_secrets(files)
    assert report.findings_count == 1
    assert "config.py" in report.findings[0]
    assert report.evidence


def test_analyze_secrets_ignores_placeholder(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "config.py", 'API_TOKEN = "changeme_your_key_here_xxxx"\n')]
    report = analyze_secrets(files)
    assert report.findings_count == 0
    assert report.evidence


def test_analyze_secrets_none_found() -> None:
    report = analyze_secrets([])
    assert report.findings_count == 0
    assert report.evidence


# --- semgrep ----------------------------------------------------------------

_RULES_DIR = Path(__file__).parent.parent.parent / "rules"


def test_analyze_semgrep_disabled_when_flag_off() -> None:
    report = analyze_semgrep(enabled=False)
    assert report.enabled is False
    assert report.findings_count == 0
    assert report.evidence


def test_analyze_semgrep_reports_not_configured_when_rules_dir_missing(tmp_path: Path) -> None:
    report = analyze_semgrep(enabled=True, files=[], rules_dir=str(tmp_path / "no-such-dir"))
    assert report.enabled is True
    assert report.error == "semgrep_not_configured"


def test_analyze_semgrep_no_scannable_files() -> None:
    report = analyze_semgrep(enabled=True, files=[], rules_dir=str(_RULES_DIR))
    assert report.enabled is True
    assert report.findings_count == 0
    assert report.error is None


def test_analyze_semgrep_real_binary_flags_eval_usage(tmp_path: Path) -> None:
    """End-to-end against the real semgrep binary and the vendored rule pack."""
    entry = _entry(tmp_path, "danger.py", "def run(cmd):\n    return eval(cmd)\n")
    report = analyze_semgrep(enabled=True, files=[entry], rules_dir=str(_RULES_DIR), timeout_seconds=30)
    assert report.error is None
    assert report.findings_count >= 1
    assert any("eval" in finding for finding in report.findings)


def test_analyze_semgrep_real_binary_clean_file_zero_findings(tmp_path: Path) -> None:
    entry = _entry(tmp_path, "clean.py", "def add(a: int, b: int) -> int:\n    return a + b\n")
    report = analyze_semgrep(enabled=True, files=[entry], rules_dir=str(_RULES_DIR), timeout_seconds=30)
    assert report.error is None
    assert report.findings_count == 0


def test_analyze_semgrep_binary_missing_is_non_fatal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import subprocess

    def _raise_not_found(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("no such binary")

    monkeypatch.setattr(subprocess, "run", _raise_not_found)
    entry = _entry(tmp_path, "danger.py", "eval('1')\n")
    report = analyze_semgrep(enabled=True, files=[entry], rules_dir=str(_RULES_DIR))
    assert report.error == "semgrep_binary_missing"
    assert report.findings_count == 0


def test_analyze_semgrep_timeout_is_non_fatal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import subprocess

    def _raise_timeout(*args: object, **kwargs: object) -> None:
        raise subprocess.TimeoutExpired(cmd="semgrep", timeout=1)

    monkeypatch.setattr(subprocess, "run", _raise_timeout)
    entry = _entry(tmp_path, "danger.py", "eval('1')\n")
    report = analyze_semgrep(enabled=True, files=[entry], rules_dir=str(_RULES_DIR), timeout_seconds=1)
    assert report.error == "semgrep_timeout"


# --- orchestrator resilience --------------------------------------------


def test_run_static_analysis_never_raises_when_an_analyzer_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("synthetic analyzer failure")

    monkeypatch.setattr(static_analysis, "analyze_complexity", _boom)
    report = run_static_analysis([], readme_score=0, settings=get_settings())
    # A crashed analyzer's section is genuinely absent (None), not backfilled
    # with a zero-value stand-in — that distinction is what lets the fallback
    # scorer tell "crashed" apart from "ran and legitimately found nothing".
    assert report.complexity is None
    assert report.docstrings is not None  # every other analyzer still ran normally
    assert any("complexity" in note for note in report.analyzer_notes)


def test_run_static_analysis_every_metric_has_evidence_on_empty_repo() -> None:
    report = run_static_analysis([], readme_score=0, settings=get_settings())
    for sub_report in (report.complexity, report.docstrings, report.heuristics, report.structure, report.secrets, report.semgrep):
        assert sub_report.evidence.strip() != ""


# --- fixture repo: every planted flaw must be caught -------------------------


def test_fixture_repo_flags_high_complexity_function() -> None:
    files = _walk_fixture()
    report = analyze_complexity(files, threshold=get_settings().complexity_threshold)
    assert report.over_threshold_count >= 1
    assert report.worst_function == "process_order"


def test_fixture_repo_has_no_docstrings() -> None:
    files = _walk_fixture()
    report = analyze_docstrings(files)
    assert report.docstring_ratio == 0.0


def test_fixture_repo_flags_hardcoded_secrets() -> None:
    files = _walk_fixture()
    report = analyze_secrets(files)
    assert report.findings_count >= 1


def test_fixture_repo_missing_scaffolding() -> None:
    files = _walk_fixture()
    report = analyze_structure(files, readme_score=0)
    assert report.has_tests_dir is False
    assert report.has_license is False
    assert report.has_ci_config is False
    assert report.has_dockerfile is False


def test_fixture_repo_full_report_every_metric_has_evidence() -> None:
    files = _walk_fixture()
    report = run_static_analysis(files, readme_score=0, settings=get_settings())
    for sub_report in (report.complexity, report.docstrings, report.heuristics, report.structure, report.secrets, report.semgrep):
        assert sub_report.evidence.strip() != ""
