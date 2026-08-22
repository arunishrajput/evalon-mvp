"""Individual static-analysis analyzers, each resilient to hostile/malformed input.

Every analyzer function here is synchronous and never raises — a parse
failure on one file contributes a note, never an exception. The orchestrator
in `app/pipeline/static_analysis.py` wraps the whole set in `asyncio.to_thread`.
"""
