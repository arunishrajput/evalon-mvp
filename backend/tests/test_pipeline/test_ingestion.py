"""Tests for stage 0-1: URL validation, capped/path-contained tree walking.

No real network or git clone here — `walk_and_enforce_caps` is exercised
directly against synthetic directory trees, and the GitHub existence check
is exercised against a fake `httpx.AsyncClient`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import get_settings
from app.core.exceptions import InvalidRepositoryUrlError, RepositoryNotAccessibleError, RepositoryTooLargeError
from app.pipeline import ingestion
from app.pipeline.ingestion import parse_github_url, validate_repository_url, walk_and_enforce_caps


def _touch(path: Path, content: bytes = b"x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/octocat/Hello-World",
        "https://github.com/octocat/Hello-World.git",
        "http://github.com/octocat/Hello-World/",
        "github.com/octocat/Hello-World",
        "https://www.github.com/octocat/Hello-World",
    ],
)
def test_parse_github_url_accepts_valid_shapes(url: str) -> None:
    owner, repo = parse_github_url(url)
    assert owner == "octocat"
    assert repo == "Hello-World"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not a url",
        "https://gitlab.com/octocat/Hello-World",
        "https://github.com/octocat",
        "https://github.com/",
    ],
)
def test_parse_github_url_rejects_invalid_shapes(url: str) -> None:
    with pytest.raises(InvalidRepositoryUrlError):
        parse_github_url(url)


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    def __init__(self, response: _FakeResponse) -> None:
        self._response = response

    async def __aenter__(self) -> "_FakeAsyncClient":
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False

    async def get(self, url: str, headers: dict | None = None) -> _FakeResponse:
        return self._response


def _patch_github_response(monkeypatch: pytest.MonkeyPatch, status_code: int, payload: dict) -> None:
    monkeypatch.setattr(
        ingestion.httpx, "AsyncClient", lambda *a, **kw: _FakeAsyncClient(_FakeResponse(status_code, payload))
    )


async def test_validate_repository_url_rejects_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_github_response(monkeypatch, 404, {})
    with pytest.raises(RepositoryNotAccessibleError):
        await validate_repository_url("https://github.com/foo/bar", settings=get_settings())


async def test_validate_repository_url_rejects_private(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_github_response(monkeypatch, 200, {"private": True})
    with pytest.raises(RepositoryNotAccessibleError):
        await validate_repository_url("https://github.com/foo/bar", settings=get_settings())


async def test_validate_repository_url_accepts_public_repo(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_github_response(monkeypatch, 200, {"private": False, "full_name": "foo/bar", "description": "desc"})
    payload = await validate_repository_url("https://github.com/foo/bar", settings=get_settings())
    assert payload["full_name"] == "foo/bar"


def test_walk_enforces_size_cap(tmp_path: Path) -> None:
    _touch(tmp_path / "big.py", b"a" * 2000)
    _touch(tmp_path / "small.py", b"b" * 2000)
    with pytest.raises(RepositoryTooLargeError):
        walk_and_enforce_caps(tmp_path, max_size_bytes=3000, max_files=100, max_binary_file_bytes=1_000_000)


def test_walk_enforces_file_count_cap(tmp_path: Path) -> None:
    for i in range(5):
        _touch(tmp_path / f"f{i}.py", b"x")
    with pytest.raises(RepositoryTooLargeError):
        walk_and_enforce_caps(tmp_path, max_size_bytes=10_000_000, max_files=3, max_binary_file_bytes=1_000_000)


def test_walk_skips_symlinks_pointing_outside_root(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside_target.txt"
    outside.write_text("secret", encoding="utf-8")

    _touch(root / "keep.py", b"print(1)")
    (root / "escape.py").symlink_to(outside)

    result = walk_and_enforce_caps(root, max_size_bytes=10_000_000, max_files=100, max_binary_file_bytes=1_000_000)
    names = {f.relative_path.name for f in result.files}
    assert names == {"keep.py"}


def test_walk_blocks_path_escape_via_symlinked_directory(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "secret.py").write_text("SECRET", encoding="utf-8")

    (root / "linked").symlink_to(outside_dir, target_is_directory=True)
    _touch(root / "keep.py", b"print(1)")

    result = walk_and_enforce_caps(root, max_size_bytes=10_000_000, max_files=100, max_binary_file_bytes=1_000_000)
    relative_paths = {str(f.relative_path) for f in result.files}
    assert relative_paths == {"keep.py"}


def test_walk_skips_excluded_directories(tmp_path: Path) -> None:
    _touch(tmp_path / "app.py", b"x")
    _touch(tmp_path / "node_modules" / "pkg" / "index.js", b"x")
    _touch(tmp_path / ".git" / "HEAD", b"x")
    _touch(tmp_path / "__pycache__" / "app.cpython-311.pyc", b"x")

    result = walk_and_enforce_caps(tmp_path, max_size_bytes=10_000_000, max_files=100, max_binary_file_bytes=1_000_000)
    relative_paths = {str(f.relative_path) for f in result.files}
    assert relative_paths == {"app.py"}


def test_walk_skips_large_binary_but_keeps_small_binary(tmp_path: Path) -> None:
    _touch(tmp_path / "small.bin", b"\x00" * 100)
    _touch(tmp_path / "big.bin", b"\x00" * (2 * 1024 * 1024))

    result = walk_and_enforce_caps(
        tmp_path, max_size_bytes=10_000_000, max_files=100, max_binary_file_bytes=1024 * 1024
    )
    names = {f.relative_path.name for f in result.files}
    assert names == {"small.bin"}
