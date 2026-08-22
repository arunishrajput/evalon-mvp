"""Stage 0-1: GitHub URL validation and shallow-clone ingestion.

Every read is path-contained under `settings.workspace_root/{submission_id}/`
via `Path.resolve().is_relative_to(root)` before any file is touched, per
`02-ARCHITECTURE.md` §8. Submitted code is never executed — this module only
clones (git metadata operations) and walks the resulting tree as text.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path

import git
import httpx
import structlog

from app.config import Settings
from app.core.exceptions import (
    CloneFailedError,
    InvalidRepositoryUrlError,
    RepositoryNotAccessibleError,
    RepositoryTooLargeError,
)

logger = structlog.get_logger("evalon")

_GITHUB_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?/?$"
)

_EXCLUDED_DIR_NAMES = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build"}


@dataclass(frozen=True)
class FileEntry:
    """One kept file from the walked clone tree."""

    relative_path: Path
    absolute_path: Path
    size_bytes: int


@dataclass(frozen=True)
class CloneResult:
    """The outcome of a capped, path-contained walk of a freshly cloned repo."""

    files: list[FileEntry]
    total_size_bytes: int
    total_files: int


def parse_github_url(repo_url: str) -> tuple[str, str]:
    """Extract `(owner, repo)` from a GitHub URL. Raises `InvalidRepositoryUrlError`."""
    match = _GITHUB_URL_RE.match(repo_url.strip())
    if match is None:
        raise InvalidRepositoryUrlError()
    return match.group("owner"), match.group("repo")


async def verify_repository_accessible(owner: str, repo: str, *, settings: Settings) -> dict:
    """Confirm the repo exists and is public via an unauthenticated GitHub API call."""
    url = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        async with httpx.AsyncClient(timeout=settings.github_api_timeout_seconds) as client:
            response = await client.get(url, headers={"Accept": "application/vnd.github+json"})
    except httpx.HTTPError as exc:
        logger.warning("github_existence_check_failed", owner=owner, repo=repo, error=str(exc))
        raise RepositoryNotAccessibleError() from exc

    if response.status_code != 200:
        raise RepositoryNotAccessibleError()
    payload = response.json()
    if payload.get("private", False):
        raise RepositoryNotAccessibleError()
    return payload


async def validate_repository_url(repo_url: str, *, settings: Settings) -> dict:
    """Regex-validate the URL, then confirm existence/visibility via GitHub.

    Returns the GitHub API's repo payload (used for `repo_name`/`repo_description`).
    """
    owner, repo = parse_github_url(repo_url)
    return await verify_repository_accessible(owner, repo, settings=settings)


def _is_probably_binary(path: Path, sample_size: int = 1024) -> bool:
    """Sniff a file's first bytes for a null byte — the standard binary heuristic."""
    try:
        with path.open("rb") as fh:
            chunk = fh.read(sample_size)
    except OSError:
        return True
    return b"\0" in chunk


def _iter_candidate_files(root: Path) -> list[Path]:
    """Walk `root`, pruning excluded directories, never following symlinked dirs."""
    candidates: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in _EXCLUDED_DIR_NAMES]
        dir_path = Path(dirpath)
        candidates.extend(dir_path / name for name in filenames)
    return candidates


def walk_and_enforce_caps(
    root: Path,
    *,
    max_size_bytes: int,
    max_files: int,
    max_binary_file_bytes: int,
) -> CloneResult:
    """Walk a cloned tree, skip excluded/binary/symlinked entries, enforce size+count caps.

    Every kept path is resolved and checked against `root` before its size is
    ever read — a symlink pointing outside the clone root is excluded, never
    followed. Raises `RepositoryTooLargeError` as soon as either cap trips.
    """
    root_resolved = root.resolve()
    files: list[FileEntry] = []
    total_size = 0

    for candidate in _iter_candidate_files(root):
        if candidate.is_symlink():
            continue
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root_resolved):
            continue
        try:
            file_stat = resolved.stat()
        except OSError:
            continue
        if not stat.S_ISREG(file_stat.st_mode):
            continue

        size = file_stat.st_size
        if size > max_binary_file_bytes and _is_probably_binary(resolved):
            continue

        total_size += size
        if total_size > max_size_bytes:
            raise RepositoryTooLargeError(
                f"This repository exceeds the {max_size_bytes // (1024 * 1024)}MB size limit for evaluation."
            )

        files.append(
            FileEntry(relative_path=resolved.relative_to(root_resolved), absolute_path=resolved, size_bytes=size)
        )
        if len(files) > max_files:
            raise RepositoryTooLargeError(
                f"This repository exceeds the {max_files}-file limit for evaluation."
            )

    return CloneResult(files=files, total_size_bytes=total_size, total_files=len(files))


def _clone_sync(repo_url: str, dest: Path) -> None:
    """Blocking shallow clone — run via `asyncio.to_thread`, never awaited directly."""
    git.Repo.clone_from(repo_url, str(dest), depth=1, single_branch=True)


async def clone_repository(
    repo_url: str,
    submission_id: uuid.UUID,
    *,
    settings: Settings,
    max_size_bytes: int,
) -> CloneResult:
    """Shallow-clone `repo_url`, then walk+cap it. Raises `CloneFailedError`/`RepositoryTooLargeError`."""
    dest = Path(settings.workspace_root) / str(submission_id)
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)

    try:
        await asyncio.wait_for(
            asyncio.to_thread(_clone_sync, repo_url, dest),
            timeout=settings.clone_timeout_seconds,
        )
    except TimeoutError as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise CloneFailedError("Cloning this repository took too long and was cancelled.") from exc
    except (git.GitError, OSError) as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise CloneFailedError() from exc

    try:
        return walk_and_enforce_caps(
            dest,
            max_size_bytes=max_size_bytes,
            max_files=settings.max_repo_files,
            max_binary_file_bytes=settings.max_binary_file_mb * 1024 * 1024,
        )
    except RepositoryTooLargeError:
        shutil.rmtree(dest, ignore_errors=True)
        raise


def cleanup_clone(submission_id: uuid.UUID, *, settings: Settings) -> None:
    """Remove the cloned repo directory, if present. Best-effort, never raises."""
    dest = Path(settings.workspace_root) / str(submission_id)
    shutil.rmtree(dest, ignore_errors=True)
