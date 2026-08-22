"""Optional semgrep hook, gated by `settings.enable_semgrep` (default `False`).

Local vendored rules only (`backend/rules/*.yml`), never the semgrep
registry — hackathon wifi can't be relied on mid-evaluation, and P4 forbids
any network call driven by submitted-repo content. Metrics/version-check
network calls are explicitly disabled via environment variables passed to
the subprocess, on top of never passing a registry config string. Runs
synchronously with a hard timeout, matching every other analyzer in this
package; a failure here is never fatal to the pipeline (`_safe` in
`static_analysis.py` already wraps every analyzer call).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from pydantic import BaseModel

from app.pipeline.ingestion import FileEntry

_MAX_FINDINGS_REPORTED = 20
_MAX_FILES_SCANNED = 500

# Only extensions the vendored rule packs (Python, JS/TS) actually cover —
# feeding semgrep every kept file (READMEs, lockfiles, config) wastes the
# timeout budget on files no rule can ever match.
_SCANNABLE_SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx"}

# Never let semgrep phone home for usage metrics or a version check — the
# only network calls this analyzer could otherwise make.
_NO_NETWORK_ENV = {"SEMGREP_SEND_METRICS": "off", "SEMGREP_ENABLE_VERSION_CHECK": "0"}


class SemgrepReport(BaseModel):
    """Antipattern/security findings from semgrep, when enabled."""

    enabled: bool
    findings_count: int = 0
    findings: list[str] = []
    evidence: str
    error: str | None = None


def _rules_available(rules_dir: Path) -> bool:
    if not rules_dir.is_dir():
        return False
    return any(rules_dir.glob("*.yml")) or any(rules_dir.glob("*.yaml"))


def _select_targets(files: list[FileEntry] | None) -> list[str]:
    return [
        str(entry.absolute_path) for entry in (files or []) if entry.absolute_path.suffix in _SCANNABLE_SUFFIXES
    ][:_MAX_FILES_SCANNED]


def _run_semgrep(rules_path: Path, targets: list[str], timeout_seconds: int) -> subprocess.CompletedProcess[str] | SemgrepReport:
    """Invoke the semgrep binary; returns a `SemgrepReport` in place of a result on any failure."""
    try:
        return subprocess.run(  # noqa: S603 - fixed binary, local-only rules, no shell
            [
                "semgrep",
                "--config", str(rules_path),
                "--json",
                "--quiet",
                "--metrics=off",
                "--disable-version-check",
                "--no-git-ignore",
                *targets,
            ],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env={**os.environ, **_NO_NETWORK_ENV},
            check=False,
        )
    except FileNotFoundError:
        return SemgrepReport(enabled=True, evidence="The semgrep binary isn't installed.", error="semgrep_binary_missing")
    except subprocess.TimeoutExpired:
        return SemgrepReport(
            enabled=True,
            evidence=f"Semgrep timed out after {timeout_seconds}s and was skipped.",
            error="semgrep_timeout",
        )


def _to_report(stdout: str, target_count: int) -> SemgrepReport:
    """Parse semgrep's `--json` output into a `SemgrepReport`."""
    try:
        payload = json.loads(stdout) if stdout else {}
    except json.JSONDecodeError:
        return SemgrepReport(
            enabled=True, evidence="Semgrep returned output that couldn't be parsed.", error="semgrep_invalid_output"
        )

    findings = [
        f"{r.get('check_id', 'unknown-rule')}: "
        f"{Path(r.get('path', '?')).name}:{r.get('start', {}).get('line', '?')}"
        for r in payload.get("results", [])
    ]
    reported = findings[:_MAX_FINDINGS_REPORTED]

    if not reported:
        return SemgrepReport(
            enabled=True, findings_count=0, findings=[], evidence=f"Semgrep scanned {target_count} file(s), 0 findings."
        )

    evidence = f"Semgrep flagged {len(findings)} finding(s) across {target_count} scanned file(s) (e.g., {reported[0]})."
    return SemgrepReport(enabled=True, findings_count=len(findings), findings=reported, evidence=evidence)


def analyze_semgrep(
    *,
    enabled: bool,
    files: list[FileEntry] | None = None,
    rules_dir: str = "rules",
    timeout_seconds: int = 60,
) -> SemgrepReport:
    """Run semgrep against the kept files, local rules only. Never raises."""
    if not enabled:
        return SemgrepReport(
            enabled=False,
            evidence="Semgrep is disabled for this evaluation (ENABLE_SEMGREP=false); "
            "antipattern scoring falls back to 0 findings.",
        )

    rules_path = Path(rules_dir)
    if not _rules_available(rules_path):
        return SemgrepReport(
            enabled=True,
            evidence="Semgrep is enabled but no vendored rule pack is installed; "
            "antipattern scoring falls back to 0 findings.",
            error="semgrep_not_configured",
        )

    targets = _select_targets(files)
    if not targets:
        return SemgrepReport(enabled=True, evidence="No Python or JavaScript/TypeScript files to scan for antipatterns.")

    result = _run_semgrep(rules_path, targets, timeout_seconds)
    if isinstance(result, SemgrepReport):
        return result
    return _to_report(result.stdout, len(targets))
