# Vendored semgrep rules

`python-security.yml` and `javascript-security.yml` are a small, hand-authored
local rule pack (not a copy of a semgrep registry pack — this build has no
network access to fetch one at demo time, and `analyze_semgrep` must never
fetch the registry at runtime regardless; see `00-START-HERE.md` delta 10).
Each covers common security antipatterns for the languages Evalon's tech-stack
detection already understands: `eval`/`exec`, shell-injection-prone subprocess
calls, unsafe deserialization (`pickle`, `yaml.load`), disabled TLS
verification, and a few JS/TS equivalents (XSS-prone `innerHTML` assignment,
`child_process.exec`, hardcoded JWT secrets).

`app/pipeline/analyzers/semgrep_runner.py`'s `analyze_semgrep` is gated by
`settings.enable_semgrep` (default `False`). When enabled, it invokes the real
`semgrep` binary (added to `backend/requirements.txt`) against this directory
with `--config <rules_dir> --metrics=off --disable-version-check`, run
synchronously with a hard `settings.semgrep_timeout_seconds` (default 60s)
timeout via `subprocess.run`, wrapped by `static_analysis.py`'s `_safe()` so a
failure degrades to an empty-but-evidenced report rather than crashing the
pipeline (P3).

To extend rule coverage later: add more `.yml` files here (semgrep's own
rule schema — `rules: [...]`, each with `id`/`languages`/`message`/`patterns`)
and commit them. Never point `--config` at a registry pack name (`p/...`) or
`auto` — that fetches over the network.
