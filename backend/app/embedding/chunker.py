"""Splits a submission's repo context and evaluation report into overlapping chunks for embedding.

Every chunk is scoped to exactly one submission by its caller — this module
has no database access and produces plain data, never persists anything.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.pipeline.context_builder import RepoContext

_WINDOW_CHARS = 1200
_OVERLAP_CHARS = 200


class Chunk(BaseModel):
    """One unit of text ready to be embedded, with enough metadata to cite it back to the source."""

    chunk_type: str
    content: str
    metadata: dict


def _windowed(text: str, *, chunk_type: str, metadata: dict) -> list[Chunk]:
    """Slide a fixed-size, overlapping window over `text`. A short text yields exactly one chunk."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= _WINDOW_CHARS:
        return [Chunk(chunk_type=chunk_type, content=text, metadata=metadata)]

    chunks: list[Chunk] = []
    start = 0
    stride = _WINDOW_CHARS - _OVERLAP_CHARS
    while start < len(text):
        window = text[start : start + _WINDOW_CHARS]
        chunks.append(Chunk(chunk_type=chunk_type, content=window, metadata={**metadata, "offset": start}))
        if start + _WINDOW_CHARS >= len(text):
            break
        start += stride
    return chunks


def chunk_repo_context(repo_context: RepoContext) -> list[Chunk]:
    """README, file-tree/tech-stack summary, and code samples — everything known before evaluation runs."""
    chunks: list[Chunk] = []

    if repo_context.readme_content:
        chunks += _windowed(repo_context.readme_content, chunk_type="readme", metadata={})

    summary_lines = [
        f"Project type: {repo_context.project_type or 'unknown'}.",
        f"Tech stack: {', '.join(repo_context.tech_stack) or 'none detected'}.",
        f"Dependencies: {', '.join(repo_context.dependencies) or 'none detected'}.",
        f"Languages: {', '.join(repo_context.language_breakdown.keys()) or 'none detected'}.",
    ]
    chunks.append(Chunk(chunk_type="file_tree", content=" ".join(summary_lines), metadata={}))

    for sample in repo_context.code_samples:
        chunks += _windowed(
            f"File: {sample.relative_path}\n\n{sample.content}",
            chunk_type="code_sample",
            metadata={"file_ref": sample.relative_path, "language": sample.language},
        )

    return chunks


def chunk_evaluation_report(report: dict) -> list[Chunk]:
    """Per-agent findings and the narrative report sections — everything the mentor explains scores from."""
    chunks: list[Chunk] = []

    summary_parts = [
        report.get("summary") or "",
        report.get("overall_assessment") or "",
        report.get("architecture_notes") or "",
    ]
    if report.get("strengths"):
        summary_parts.append("Strengths: " + "; ".join(report["strengths"]))
    if report.get("weaknesses"):
        summary_parts.append("Weaknesses: " + "; ".join(report["weaknesses"]))
    chunks += _windowed(
        "\n".join(p for p in summary_parts if p), chunk_type="report_summary", metadata={}
    )

    for row in report.get("agent_results", []):
        findings = "; ".join(
            f"{item.get('finding', '')} ({item.get('impact', '')})" for item in row.get("evidence", [])
        )
        content = (
            f"Criterion: {row.get('criterion')}. Agent: {row.get('agent_id')}. "
            f"Findings: {findings or 'none'}. Reasoning: {row.get('reasoning', '')}"
        )
        chunks += _windowed(
            content, chunk_type="agent_finding", metadata={"agent_id": row.get("agent_id"), "criterion": row.get("criterion")}
        )

    return chunks
