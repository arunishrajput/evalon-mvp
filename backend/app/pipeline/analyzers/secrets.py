"""Local regex secrets scanner. Never echoes the matched value itself, only its location."""

from __future__ import annotations

import re

from pydantic import BaseModel

from app.pipeline.ingestion import FileEntry

_MAX_FINDINGS_REPORTED = 20
_MAX_FILE_BYTES = 500_000

_PLACEHOLDER_MARKERS = (
    "changeme", "example", "xxxx", "your_", "<", "{{", "todo", "dummy", "test", "sample", "redacted", "fake",
)

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "AWS secret access key",
        re.compile(r"(?i)(aws_secret_access_key|aws_secret_key)\s*[:=]\s*['\"]([A-Za-z0-9/+=]{40})['\"]"),
    ),
    ("Private key header", re.compile(r"-----BEGIN (RSA|EC|DSA|OPENSSH|)\s?PRIVATE KEY-----")),
    (
        "Generic secret-like assignment",
        re.compile(r"(?i)\b(api_?key|secret|token|password|passwd|pwd)\b\s*[:=]\s*['\"]([A-Za-z0-9_\-+/=]{16,})['\"]"),
    ),
]


class SecretsReport(BaseModel):
    """Regex-detected hardcoded-secret candidates. Locations only — never the value."""

    findings_count: int
    findings: list[str]
    evidence: str


def _read_text(path) -> str | None:
    try:
        data = path.read_bytes()[:_MAX_FILE_BYTES]
    except OSError:
        return None
    return data.decode("utf-8", errors="ignore")


def _looks_like_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def _scan_file(entry: FileEntry) -> list[str]:
    text = _read_text(entry.absolute_path)
    if not text:
        return []
    findings: list[str] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for label, pattern in _PATTERNS:
            match = pattern.search(line)
            if not match:
                continue
            captured = match.group(match.lastindex) if match.lastindex else match.group(0)
            if _looks_like_placeholder(captured):
                continue
            findings.append(f"{label} in {entry.relative_path}:{line_no}")
    return findings


def analyze_secrets(files: list[FileEntry]) -> SecretsReport:
    """Scan every kept file for hardcoded-secret-shaped strings. Never raises."""
    all_findings: list[str] = []
    for entry in files:
        try:
            all_findings.extend(_scan_file(entry))
        except (re.error, ValueError):
            continue

    if not all_findings:
        return SecretsReport(findings_count=0, findings=[], evidence="No potential hardcoded secrets detected.")

    reported = all_findings[:_MAX_FINDINGS_REPORTED]
    evidence = f"{len(all_findings)} potential secret(s) detected (e.g., {reported[0]})."
    return SecretsReport(findings_count=len(all_findings), findings=reported, evidence=evidence)
