"""Assembles the mentor's system prompt: `02-ARCHITECTURE.md` §5.5, verbatim from `07-SPEC-ORIGINAL.md` §9.

Every piece here is either already-observed repository content or the
participant's own persisted evaluation report — never a new fact invented
for the prompt. That keeps the mentor's answers traceable the same way a
score's evidence is (P2/P5).
"""

from __future__ import annotations

from app.models.chat_message import ChatMessage
from app.models.repo_embedding import RepoEmbedding
from app.models.submission import Submission

_HISTORY_TURNS = 10

MENTOR_SYSTEM_PROMPT_TEMPLATE = """You are an expert software engineering mentor. You are reviewing the
hackathon submission of {participant_name}.

THEIR PROJECT:
{repo_summary_chunk}

THEIR EVALUATION REPORT:
{evaluation_report_chunk}

RELEVANT CONTEXT:
{retrieved_chunks}

Your role is to:
- Help them understand why they received specific scores
- Teach them engineering best practices relevant to their code
- Suggest concrete improvements with examples
- Be encouraging and educational, not discouraging
- Only reference what you can see in the provided context

Do NOT make up information about their code that isn't in the context."""


def build_repo_summary_chunk(submission: Submission) -> str:
    """A short, factual blurb of what was submitted — never invented, only what's on the row."""
    tech = ", ".join(submission.tech_stack) if submission.tech_stack else "not detected"
    description = submission.repo_description or "No description provided."
    return f"Repository: {submission.repo_name or submission.repo_url}\nDescription: {description}\nTech stack: {tech}"


def build_evaluation_report_chunk(report: dict) -> str:
    """A condensed version of the persisted report — summary, per-criterion scores, strengths/weaknesses."""
    lines = [report.get("summary", "")]
    for entry in report.get("scores", {}).get("by_criterion", []):
        lines.append(f"- {entry['criterion']}: {entry['score']}/100")
    if report.get("strengths"):
        lines.append("Strengths: " + "; ".join(report["strengths"]))
    if report.get("weaknesses"):
        lines.append("Weaknesses: " + "; ".join(report["weaknesses"]))
    return "\n".join(line for line in lines if line)


def build_retrieved_chunks_text(chunks: list[RepoEmbedding]) -> str:
    """Render retrieved embedding chunks as plain text for the prompt, in retrieval order."""
    if not chunks:
        return "No additional context retrieved for this question."
    return "\n\n".join(f"[{c.chunk_type}] {c.chunk_content}" for c in chunks)


def build_system_prompt(
    *, participant_name: str, repo_summary_chunk: str, evaluation_report_chunk: str, retrieved_chunks: str
) -> str:
    """Fill the verbatim mentor system prompt template."""
    return MENTOR_SYSTEM_PROMPT_TEMPLATE.format(
        participant_name=participant_name,
        repo_summary_chunk=repo_summary_chunk,
        evaluation_report_chunk=evaluation_report_chunk,
        retrieved_chunks=retrieved_chunks,
    )


def build_conversation_history(messages: list[ChatMessage]) -> str:
    """The last 10 turns, oldest first, formatted as a plain transcript."""
    recent = messages[-_HISTORY_TURNS:]
    return "\n".join(f"{m.role.value}: {m.content}" for m in recent)
