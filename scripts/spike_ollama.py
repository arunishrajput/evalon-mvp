"""Phase 0 recon spike: prove native Ollama meets the timing budget the whole
build assumes, and that its load/unload control works.

Stdlib only — no pip installs this phase (see CLAUDE.md Phase 0 constraints).
Run: python scripts/spike_ollama.py
"""

from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.error
import urllib.request

OLLAMA_BASE_URL = "http://localhost:11434"
INFERENCE_MODEL = "qwen2.5-coder:7b"
RUNS = 3
MEDIAN_WARN_THRESHOLD_SECONDS = 25.0

PROMPT = (
    "Analyze this repository description and respond with a JSON object "
    "matching exactly this schema: "
    '{"project_type": string, "primary_language": string, "confidence": number}. '
    "Repository: a Python web API using FastAPI and PostgreSQL, "
    "with a Next.js TypeScript frontend."
)


def post_json(path: str, payload: dict, timeout: float = 60.0) -> dict:
    """POST a JSON payload to the local Ollama server and return the parsed response."""
    url = f"{OLLAMA_BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def get_json(path: str, timeout: float = 10.0) -> dict:
    """GET a JSON response from the local Ollama server."""
    url = f"{OLLAMA_BASE_URL}{path}"
    request = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def run_generation() -> tuple[float, bool]:
    """Run one structured generation call, returning (wall_seconds, json_parsed_ok)."""
    payload = {
        "model": INFERENCE_MODEL,
        "prompt": PROMPT,
        "format": "json",
        "stream": False,
    }
    start = time.monotonic()
    response = post_json("/api/generate", payload)
    elapsed = time.monotonic() - start

    raw_output = response.get("response", "")
    try:
        parsed = json.loads(raw_output)
        ok = all(key in parsed for key in ("project_type", "primary_language", "confidence"))
    except json.JSONDecodeError:
        ok = False
    return elapsed, ok


def step3_structured_generation() -> list[tuple[float, bool]]:
    """Run the structured generation 3x and print per-run and median timing."""
    print(f"\n=== Step 3: {RUNS}x structured generation ({INFERENCE_MODEL}) ===")
    results: list[tuple[float, bool]] = []
    for i in range(1, RUNS + 1):
        elapsed, ok = run_generation()
        results.append((elapsed, ok))
        print(f"  run {i}: {elapsed:.2f}s  json_parsed={ok}")

    median = statistics.median(elapsed for elapsed, _ in results)
    print(f"  median: {median:.2f}s")
    if median > MEDIAN_WARN_THRESHOLD_SECONDS:
        print(
            f"  !!! WARNING: median {median:.2f}s exceeds {MEDIAN_WARN_THRESHOLD_SECONDS}s "
            "threshold — every downstream timeout must be reconsidered."
        )
    return results


def _is_loaded(ps: dict) -> bool:
    return any(m.get("model") == INFERENCE_MODEL for m in ps.get("models", []))


def step4_load_unload_control(poll_timeout: float = 10.0, poll_interval: float = 0.5) -> dict:
    """Verify /api/ps reflects load after generation and eviction after keep_alive=0.

    Eviction happens asynchronously after the generate call returns, so this polls
    /api/ps for up to poll_timeout seconds rather than checking exactly once.
    """
    print("\n=== Step 4: load/unload control ===")

    ps_before = get_json("/api/ps")
    print(f"  GET /api/ps (before): loaded={_is_loaded(ps_before)}")

    post_json(
        "/api/generate",
        {"model": INFERENCE_MODEL, "prompt": "ping", "stream": False, "keep_alive": 0},
    )

    deadline = time.monotonic() + poll_timeout
    ps_after = get_json("/api/ps")
    poll_count = 1
    while _is_loaded(ps_after) and time.monotonic() < deadline:
        time.sleep(poll_interval)
        ps_after = get_json("/api/ps")
        poll_count += 1

    evicted = not _is_loaded(ps_after)
    print(f"  GET /api/ps (after keep_alive=0, {poll_count} poll(s)): loaded={_is_loaded(ps_after)}")
    print(f"  evicted: {evicted}")
    return {"ps_before": ps_before, "ps_after": ps_after, "evicted": evicted}


def main() -> int:
    print("=== Step 1: version ===")
    try:
        version = get_json("/api/version")
        print(f"  {version}")
    except (urllib.error.URLError, OSError) as exc:
        print(f"  FAILED: {exc}")
        print("  Native Ollama is not reachable. Stop — do not proceed.")
        return 1

    gen_results = step3_structured_generation()
    load_unload = step4_load_unload_control()

    all_parsed = all(ok for _, ok in gen_results)
    median = statistics.median(elapsed for elapsed, _ in gen_results)

    print("\n=== Summary ===")
    print(f"  median generation time: {median:.2f}s")
    print(f"  all runs JSON-parsed:   {all_parsed}")
    print(f"  eviction confirmed:     {load_unload['evicted']}")

    return 0 if all_parsed and load_unload["evicted"] else 1


if __name__ == "__main__":
    sys.exit(main())
