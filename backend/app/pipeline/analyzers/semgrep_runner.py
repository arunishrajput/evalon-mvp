"""Optional semgrep hook, gated by `settings.enable_semgrep` (default `False`).

TODO(evalon): not wired to a real `semgrep` invocation yet — the pip package
and its vendored rule pack under `backend/rules/` are cut for this phase (see
the build plan's cut ladder item 5 and `FUTURE_SCOPE.md`). This module exists
so enabling it later is a config + dependency change, not a rewrite: once
`semgrep` is installed and rules are vendored, replace `analyze_semgrep`'s
enabled branch with a real subprocess call (local rules only, hard timeout,
never fetch the registry — per `00-START-HERE.md` delta 10).
"""

from __future__ import annotations

from pydantic import BaseModel


class SemgrepReport(BaseModel):
    """Antipattern/security findings from semgrep, when enabled."""

    enabled: bool
    findings_count: int = 0
    findings: list[str] = []
    evidence: str
    error: str | None = None


def analyze_semgrep(*, enabled: bool) -> SemgrepReport:
    """Return a disabled-state report; never raises, never blocks on a missing binary."""
    if not enabled:
        return SemgrepReport(
            enabled=False,
            evidence="Semgrep is disabled for this evaluation (ENABLE_SEMGREP=false); "
            "antipattern scoring falls back to 0 findings.",
        )
    return SemgrepReport(
        enabled=True,
        evidence="Semgrep is enabled but no vendored rule pack is installed yet; "
        "antipattern scoring falls back to 0 findings.",
        error="semgrep_not_configured",
    )
