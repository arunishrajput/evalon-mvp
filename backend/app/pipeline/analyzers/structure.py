"""File-structure signal: tests dir, CI config, Dockerfile, `.env.example`, `.gitignore`, LICENSE.

README scoring itself was already done in Phase 6 (`file_processor.score_readme`)
and is passed in here rather than recomputed.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.pipeline.ingestion import FileEntry

_TEST_DIR_NAMES = {"tests", "test", "__tests__", "spec"}
_CI_PATH_PREFIXES = (".github/workflows/",)
_CI_FILE_NAMES = {".gitlab-ci.yml", ".travis.yml", "azure-pipelines.yml", ".circleci/config.yml"}
_DOCKERFILE_NAMES = {"dockerfile", "docker-compose.yml", "docker-compose.yaml"}
_ENV_EXAMPLE_NAMES = {".env.example", ".env.sample"}
_LICENSE_NAMES = {"license", "license.md", "license.txt", "copying"}
_GITIGNORE_PATTERNS = (
    "node_modules", "__pycache__", ".env", "venv", "*.pyc", "dist", "build", ".DS_Store",
)


class StructureReport(BaseModel):
    """Presence/quality of the scaffolding that signals a maintained project."""

    has_tests_dir: bool
    has_ci_config: bool
    has_dockerfile: bool
    has_env_example: bool
    has_gitignore: bool
    gitignore_quality_pct: int | None = None
    has_license: bool
    readme_score: int
    evidence: str


def _top_level_names(files: list[FileEntry]) -> set[str]:
    return {f.relative_path.parts[0].lower() for f in files if f.relative_path.parts}


def _has_ci_config(files: list[FileEntry]) -> bool:
    for entry in files:
        rel = str(entry.relative_path).replace("\\", "/").lower()
        if rel.startswith(_CI_PATH_PREFIXES) or rel in _CI_FILE_NAMES:
            return True
    return False


def _gitignore_quality(files: list[FileEntry]) -> int | None:
    gitignore = next((f for f in files if f.relative_path.name == ".gitignore" and len(f.relative_path.parts) == 1), None)
    if gitignore is None:
        return None
    try:
        text = gitignore.absolute_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return 0
    matched = sum(1 for pattern in _GITIGNORE_PATTERNS if pattern in text)
    return round(matched / len(_GITIGNORE_PATTERNS) * 100)


def analyze_structure(files: list[FileEntry], *, readme_score: int) -> StructureReport:
    """Scan the top-level tree for maintenance scaffolding. Never raises."""
    top_level = _top_level_names(files)
    has_tests_dir = bool(top_level & _TEST_DIR_NAMES)
    has_ci_config = _has_ci_config(files)
    has_dockerfile = bool(top_level & _DOCKERFILE_NAMES)
    has_env_example = bool(top_level & _ENV_EXAMPLE_NAMES)
    has_license = bool(top_level & _LICENSE_NAMES)
    gitignore_quality = _gitignore_quality(files)
    has_gitignore = gitignore_quality is not None

    evidence = (
        f"tests/: {'present' if has_tests_dir else 'missing'}. "
        f"CI config: {'present' if has_ci_config else 'missing'}. "
        f"Dockerfile: {'present' if has_dockerfile else 'missing'}. "
        f".env.example: {'present' if has_env_example else 'missing'}. "
        f".gitignore: {f'{gitignore_quality}% common patterns covered' if has_gitignore else 'missing'}. "
        f"LICENSE: {'present' if has_license else 'missing'}. "
        f"README score: {readme_score}/100."
    )

    return StructureReport(
        has_tests_dir=has_tests_dir,
        has_ci_config=has_ci_config,
        has_dockerfile=has_dockerfile,
        has_env_example=has_env_example,
        has_gitignore=has_gitignore,
        gitignore_quality_pct=gitignore_quality,
        has_license=has_license,
        readme_score=readme_score,
        evidence=evidence,
    )
