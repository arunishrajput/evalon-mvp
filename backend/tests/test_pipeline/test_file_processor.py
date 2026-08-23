"""Tests for stage 2: language breakdown, project type, dependencies, README scoring."""

from __future__ import annotations

import json
from pathlib import Path

from app.models.enums import ProjectCategory
from app.pipeline.file_processor import (
    build_tech_stack,
    derive_category,
    detect_language_breakdown,
    detect_project_type,
    extract_dependencies,
    find_readme,
    score_readme,
)
from app.pipeline.ingestion import FileEntry


def _entry(root: Path, relative: str, content: str) -> FileEntry:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return FileEntry(relative_path=Path(relative), absolute_path=path, size_bytes=len(content.encode()))


def test_detect_language_breakdown_counts_files_and_lines(tmp_path: Path) -> None:
    files = [
        _entry(tmp_path, "app.py", "line1\nline2\nline3\n"),
        _entry(tmp_path, "utils.py", "line1\n"),
        _entry(tmp_path, "index.js", "console.log(1)\n"),
    ]
    breakdown = detect_language_breakdown(files)
    assert breakdown["Python"] == {"files": 2, "lines": 6}
    assert breakdown["JavaScript"] == {"files": 1, "lines": 2}


def test_detect_project_type_from_python_manifest(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "requirements.txt", "flask\n")]
    assert detect_project_type(files) == "Python"


def test_detect_project_type_from_node_manifest(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "package.json", "{}")]
    assert detect_project_type(files) == "Node.js"


def test_detect_project_type_none_without_manifest(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "app.py", "print(1)\n")]
    assert detect_project_type(files) is None


def test_extract_dependencies_from_requirements_txt(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "requirements.txt", "flask==2.0\n# comment\nrequests>=2.0\n\n-e .\n")]
    assert extract_dependencies(files) == ["flask", "requests"]


def test_extract_dependencies_from_package_json(tmp_path: Path) -> None:
    content = json.dumps({"dependencies": {"react": "^18.0"}, "devDependencies": {"eslint": "^8.0"}})
    files = [_entry(tmp_path, "package.json", content)]
    assert extract_dependencies(files) == ["eslint", "react"]


def test_build_tech_stack_uses_known_dependency_display_names() -> None:
    stack = build_tech_stack("Python", ["fastapi", "sqlalchemy", "unknownlib"], {})
    assert stack == ["Python", "FastAPI", "SQLAlchemy"]


def test_build_tech_stack_falls_back_to_primary_language_by_lines() -> None:
    breakdown = {"Python": {"files": 2, "lines": 100}, "Markdown": {"files": 1, "lines": 5}}
    assert build_tech_stack(None, [], breakdown) == ["Python"]


def test_derive_category_matches_ai_ml_dependency() -> None:
    assert derive_category(["torch", "flask"]) == ProjectCategory.AI_ML


def test_derive_category_matches_blockchain_dependency() -> None:
    assert derive_category(["web3", "express"]) == ProjectCategory.BLOCKCHAIN


def test_derive_category_matches_cybersecurity_dependency() -> None:
    assert derive_category(["scapy"]) == ProjectCategory.CYBERSECURITY


def test_derive_category_falls_back_to_web_dev() -> None:
    assert derive_category(["fastapi", "sqlalchemy"]) == ProjectCategory.WEB_DEV


def test_derive_category_falls_back_to_other_when_no_keyword_matches() -> None:
    assert derive_category(["unknownlib"]) == ProjectCategory.OTHER


def test_derive_category_is_case_insensitive() -> None:
    assert derive_category(["TensorFlow"]) == ProjectCategory.AI_ML


def test_derive_category_empty_dependencies_falls_back_to_other() -> None:
    assert derive_category([]) == ProjectCategory.OTHER


def test_find_readme_matches_root_level_case_insensitively(tmp_path: Path) -> None:
    files = [_entry(tmp_path, "README.md", "# Hi\n"), _entry(tmp_path, "docs/README.md", "# Nested\n")]
    entry = find_readme(files)
    assert entry is not None
    assert entry.relative_path == Path("README.md")


def test_score_readme_empty_or_missing_scores_zero() -> None:
    assert score_readme(None) == 0
    assert score_readme("   ") == 0


def test_score_readme_full_scores_100() -> None:
    readme = (
        "# My Project\n\n"
        "A tool that does something useful and is described in enough detail to "
        "count, well over a hundred characters long in total.\n\n"
        "## Installation\n\npip install my-project\n\n"
        "## Usage\n\nRun `my-project run` to start.\n\n"
        "## Architecture\n\nSee the design doc for how it works.\n\n"
        "## License\n\nMIT. See a demo at https://example.com/demo.gif\n"
    )
    assert score_readme(readme) == 100


def test_score_readme_partial_scores_between_zero_and_hundred() -> None:
    readme = (
        "# My Project\n\nJust a short description with enough length to count as "
        "real content here, well over a hundred characters for sure.\n"
    )
    score = score_readme(readme)
    assert 0 < score < 100
