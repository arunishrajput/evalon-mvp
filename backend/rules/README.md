# Vendored semgrep rules

Empty by design this phase. `app/pipeline/analyzers/semgrep_runner.py` is
gated by `settings.enable_semgrep` (default `False`) and does not invoke a
real semgrep binary yet — see that module's docstring and `FUTURE_SCOPE.md`.

To enable semgrep for real:

1. Vendor rule packs here (e.g. `p/security-audit`, `p/secrets`) — download
   once, on a machine with network access, and commit them. **Never** fetch
   the registry at runtime; hackathon wifi will fail (`00-START-HERE.md`
   delta 10).
2. Add `semgrep` to `backend/requirements.txt`.
3. Replace `analyze_semgrep`'s enabled branch in `semgrep_runner.py` with a
   real `semgrep --config backend/rules --json` subprocess call (run via
   `asyncio.to_thread`, since it can take up to the full timeout), wrapped in
   a hard `settings.semgrep_timeout_seconds` timeout, failure non-fatal.
4. Set `ENABLE_SEMGREP=true`.
