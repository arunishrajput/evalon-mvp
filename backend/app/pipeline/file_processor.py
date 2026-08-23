"""Stage 2: file tree summary, language breakdown, project type, dependencies, README score.

Pure functions over a `FileEntry` list from `ingestion.walk_and_enforce_caps` —
no DB, no network, no execution. Every read is text-only, matching P4.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from app.models.enums import ProjectCategory
from app.pipeline.ingestion import FileEntry

_EXTENSION_LANGUAGE: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".sh": "Shell",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sql": "SQL",
}

_MANIFEST_PROJECT_TYPE: dict[str, str] = {
    "package.json": "Node.js",
    "requirements.txt": "Python",
    "setup.py": "Python",
    "pyproject.toml": "Python",
    "pom.xml": "Java",
    "build.gradle": "Java",
    "go.mod": "Go",
    "Cargo.toml": "Rust",
    "Gemfile": "Ruby",
}

_DEPENDENCY_DISPLAY_NAMES: dict[str, str] = {
    "fastapi": "FastAPI",
    "flask": "Flask",
    "django": "Django",
    "react": "React",
    "next": "Next.js",
    "express": "Express",
    "vue": "Vue",
    "angular": "Angular",
    "sqlalchemy": "SQLAlchemy",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "torch": "PyTorch",
    "tensorflow": "TensorFlow",
    "redis": "Redis",
    "requests": "Requests",
}

README_SCORE_WEIGHTS: dict[str, int] = {
    "description": 20,
    "setup": 20,
    "usage": 20,
    "demo_link": 15,
    "architecture": 15,
    "license": 10,
}

_README_NAMES = {"readme.md", "readme.rst", "readme.txt", "readme"}

_SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "setup": re.compile(r"^#+\s*(install|setup|getting started|quick ?start)", re.IGNORECASE | re.MULTILINE),
    "usage": re.compile(r"^#+\s*(usage|how to use|examples?)", re.IGNORECASE | re.MULTILINE),
    "architecture": re.compile(r"^#+\s*(architecture|design|how it works|structure)", re.IGNORECASE | re.MULTILINE),
    "license": re.compile(r"^#+\s*(license|licence)", re.IGNORECASE | re.MULTILINE),
}
_DEMO_LINK_PATTERN = re.compile(r"https?://\S+\.(gif|mp4|png|jpg|jpeg)|demo", re.IGNORECASE)

_VERSION_SPECIFIER_RE = re.compile(r"[<>=!~\[\s;].*$")


def _read_text(path: Path, max_bytes: int = 2_000_000) -> str | None:
    """Best-effort UTF-8 read, truncated at `max_bytes`. Returns `None` on any I/O error."""
    try:
        data = path.read_bytes()[:max_bytes]
    except OSError:
        return None
    return data.decode("utf-8", errors="ignore")


def _top_level_files(files: list[FileEntry]) -> dict[str, FileEntry]:
    """Map filename -> entry for files sitting directly at the repo root."""
    return {f.relative_path.name: f for f in files if len(f.relative_path.parts) == 1}


def build_file_tree_summary(files: list[FileEntry]) -> dict:
    """Total file count, total size, and top-level directory names."""
    top_level_dirs = sorted({f.relative_path.parts[0] for f in files if len(f.relative_path.parts) > 1})
    return {
        "total_files": len(files),
        "total_size_bytes": sum(f.size_bytes for f in files),
        "top_level_dirs": top_level_dirs,
    }


def detect_language_breakdown(files: list[FileEntry]) -> dict[str, dict[str, int]]:
    """Per-language file and line counts, by extension."""
    breakdown: dict[str, dict[str, int]] = {}
    for entry in files:
        language = _EXTENSION_LANGUAGE.get(entry.relative_path.suffix.lower())
        if language is None:
            continue
        text = _read_text(entry.absolute_path)
        lines = text.count("\n") + 1 if text else 0
        stats = breakdown.setdefault(language, {"files": 0, "lines": 0})
        stats["files"] += 1
        stats["lines"] += lines
    return breakdown


def detect_project_type(files: list[FileEntry]) -> str | None:
    """Primary framework/language from root-level manifest files."""
    names = set(_top_level_files(files))
    for manifest, project_type in _MANIFEST_PROJECT_TYPE.items():
        if manifest in names:
            return project_type
    return None


def _normalize_dependency_name(raw: str) -> str:
    """Strip version specifiers/extras from a PEP 508-ish or npm-ish dependency string."""
    return _VERSION_SPECIFIER_RE.sub("", raw).strip().strip("\"'")


def _deps_from_package_json(entry: FileEntry) -> set[str]:
    text = _read_text(entry.absolute_path)
    if not text:
        return set()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return set()
    return set(data.get("dependencies", {})) | set(data.get("devDependencies", {}))


def _deps_from_requirements_txt(entry: FileEntry) -> set[str]:
    text = _read_text(entry.absolute_path)
    if not text:
        return set()
    deps = set()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("-"):
            deps.add(_normalize_dependency_name(line))
    return {d for d in deps if d}


def _deps_from_toml(entry: FileEntry, *, table_path: tuple[str, ...]) -> set[str]:
    text = _read_text(entry.absolute_path)
    if not text:
        return set()
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return set()
    node: object = data
    for key in table_path:
        if not isinstance(node, dict):
            return set()
        node = node.get(key, {})
    if isinstance(node, list):
        return {_normalize_dependency_name(str(item)) for item in node}
    if isinstance(node, dict):
        return set(node.keys())
    return set()


def _deps_from_go_mod(entry: FileEntry) -> set[str]:
    text = _read_text(entry.absolute_path)
    if not text:
        return set()
    return {match.group(1) for match in re.finditer(r"^\s*([\w./-]+)\s+v[\d.]", text, re.MULTILINE)}


def extract_dependencies(files: list[FileEntry]) -> list[str]:
    """Best-effort dependency names from whichever root manifest is present."""
    top_level = _top_level_files(files)
    deps: set[str] = set()

    if "package.json" in top_level:
        deps |= _deps_from_package_json(top_level["package.json"])
    if "requirements.txt" in top_level:
        deps |= _deps_from_requirements_txt(top_level["requirements.txt"])
    if "pyproject.toml" in top_level:
        deps |= _deps_from_toml(top_level["pyproject.toml"], table_path=("project", "dependencies"))
    if "Cargo.toml" in top_level:
        deps |= _deps_from_toml(top_level["Cargo.toml"], table_path=("dependencies",))
    if "go.mod" in top_level:
        deps |= _deps_from_go_mod(top_level["go.mod"])

    return sorted({d for d in deps if d})


def build_tech_stack(
    project_type: str | None, dependencies: list[str], language_breakdown: dict[str, dict[str, int]]
) -> list[str]:
    """A short, display-ready tech stack list for the dashboard/report."""
    stack: list[str] = []
    if project_type:
        stack.append(project_type)
    for dep in dependencies:
        display = _DEPENDENCY_DISPLAY_NAMES.get(dep.lower())
        if display and display not in stack:
            stack.append(display)
    if not stack and language_breakdown:
        primary = max(language_breakdown.items(), key=lambda kv: kv[1]["lines"])[0]
        stack.append(primary)
    return stack


# Ordered so the first matching category wins when a repo's dependencies span
# more than one (e.g. a Flask app that also imports pandas reads as AI_ML/
# DATA_SCIENCE before the generic WEB_DEV catch-all, since a data/ML signal
# is the more specific classification).
_CATEGORY_KEYWORDS: dict[ProjectCategory, frozenset[str]] = {
    ProjectCategory.AI_ML: frozenset(
        {
            "torch", "tensorflow", "keras", "scikit-learn", "sklearn", "transformers", "huggingface_hub",
            "langchain", "openai", "anthropic", "spacy", "nltk", "xgboost", "lightgbm", "opencv-python",
            "mediapipe", "diffusers", "onnx", "onnxruntime", "mlflow", "jax",
        }
    ),
    ProjectCategory.BLOCKCHAIN: frozenset(
        {
            "web3", "ethers", "solidity", "hardhat", "truffle", "ganache", "solana", "anchor", "wagmi",
            "viem", "@openzeppelin", "brownie", "eth-brownie", "web3j",
        }
    ),
    ProjectCategory.CYBERSECURITY: frozenset(
        {"scapy", "pwntools", "yara-python", "impacket", "capstone", "pycryptodome", "python-nmap"}
    ),
    ProjectCategory.DATA_SCIENCE: frozenset(
        {"pandas", "numpy", "matplotlib", "seaborn", "jupyter", "scipy", "dash", "streamlit", "plotly", "statsmodels"}
    ),
    ProjectCategory.MOBILE_DEV: frozenset({"react-native", "expo", "flutter"}),
    ProjectCategory.GAME_DEV: frozenset({"pygame", "phaser", "three", "babylonjs", "panda3d"}),
    ProjectCategory.DEVOPS_INFRA: frozenset({"boto3", "kubernetes", "ansible", "pulumi", "docker"}),
    ProjectCategory.WEB_DEV: frozenset(
        {"react", "next", "vue", "angular", "express", "django", "flask", "fastapi", "svelte", "nuxt", "rails", "laravel"}
    ),
}


def derive_category(dependencies: list[str]) -> ProjectCategory:
    """Best-effort domain category from raw dependency names. Falls back to `OTHER`."""
    normalized = {dep.lower() for dep in dependencies}
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if normalized & keywords:
            return category
    return ProjectCategory.OTHER


def find_readme(files: list[FileEntry]) -> FileEntry | None:
    """The root-level README file, if one exists."""
    for name, entry in _top_level_files(files).items():
        if name.lower() in _README_NAMES:
            return entry
    return None


def read_readme_text(entry: FileEntry | None) -> str | None:
    """Best-effort text of a README entry, or `None` if there isn't one."""
    if entry is None:
        return None
    return _read_text(entry.absolute_path)


def score_readme(readme_text: str | None) -> int:
    """0-100 across description, setup, usage, demo link, architecture, license."""
    if not readme_text or not readme_text.strip():
        return 0
    body = readme_text.strip()
    score = README_SCORE_WEIGHTS["description"] if len(body) > 100 else 0
    for key in ("setup", "usage", "architecture", "license"):
        if _SECTION_PATTERNS[key].search(body):
            score += README_SCORE_WEIGHTS[key]
    if _DEMO_LINK_PATTERN.search(body):
        score += README_SCORE_WEIGHTS["demo_link"]
    return min(score, 100)
