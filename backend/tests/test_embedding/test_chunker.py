"""`app/embedding/chunker.py`: overlapping windows, and coverage of every source type."""

from __future__ import annotations

from app.embedding.chunker import (
    _WINDOW_CHARS,
    chunk_evaluation_report,
    chunk_repo_context,
)
from tests.test_agents.conftest import make_repo_context


def test_short_readme_yields_one_chunk() -> None:
    context = make_repo_context(readme_content="A short readme.")
    chunks = chunk_repo_context(context)
    readme_chunks = [c for c in chunks if c.chunk_type == "readme"]
    assert len(readme_chunks) == 1
    assert readme_chunks[0].content == "A short readme."


def test_long_readme_splits_into_overlapping_windows() -> None:
    long_text = "word " * (_WINDOW_CHARS // 2)  # well over one window's worth of characters
    context = make_repo_context(readme_content=long_text)
    chunks = chunk_repo_context(context)
    readme_chunks = [c for c in chunks if c.chunk_type == "readme"]

    assert len(readme_chunks) > 1
    for chunk in readme_chunks:
        assert len(chunk.content) <= _WINDOW_CHARS
    # Consecutive windows overlap: the tail of one reappears at the head of the next.
    assert readme_chunks[0].content[-100:] in readme_chunks[1].content


def test_chunk_repo_context_covers_file_tree_and_code_samples() -> None:
    context = make_repo_context()
    from app.pipeline.context_builder import CodeSample

    context = context.model_copy(update={
        "code_samples": [CodeSample(relative_path="app/main.py", language="Python", content="def f(): pass", line_count=1, truncated=False)]
    })
    chunks = chunk_repo_context(context)
    types = {c.chunk_type for c in chunks}
    assert "file_tree" in types
    assert "code_sample" in types
    sample_chunk = next(c for c in chunks if c.chunk_type == "code_sample")
    assert sample_chunk.metadata["file_ref"] == "app/main.py"
    assert "def f()" in sample_chunk.content


def test_chunk_evaluation_report_extracts_agent_findings() -> None:
    report = {
        "summary": "Solid submission overall.",
        "overall_assessment": "",
        "architecture_notes": "",
        "strengths": ["Clean separation of concerns"],
        "weaknesses": ["No test coverage"],
        "agent_results": [
            {
                "agent_id": "code_quality",
                "criterion": "Code Quality",
                "evidence": [{"finding": "13 of 638 functions exceed complexity 10", "impact": "Harder to maintain"}],
                "reasoning": "Complexity is the main concern.",
            }
        ],
    }
    chunks = chunk_evaluation_report(report)
    finding_chunks = [c for c in chunks if c.chunk_type == "agent_finding"]
    assert len(finding_chunks) == 1
    assert "13 of 638 functions exceed complexity 10" in finding_chunks[0].content
    assert finding_chunks[0].metadata == {"agent_id": "code_quality", "criterion": "Code Quality"}

    summary_chunks = [c for c in chunks if c.chunk_type == "report_summary"]
    assert any("Clean separation of concerns" in c.content for c in summary_chunks)


def test_empty_readme_and_report_produce_no_chunks_for_that_source() -> None:
    context = make_repo_context(readme_content=None)
    assert not [c for c in chunk_repo_context(context) if c.chunk_type == "readme"]

    empty_report_chunks = chunk_evaluation_report({"agent_results": []})
    assert not [c for c in empty_report_chunks if c.chunk_type == "agent_finding"]
