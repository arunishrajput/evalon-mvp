"""Language-agnostic heuristic analyzer — replaces ESLint (delta 9, `00-START-HERE.md`).

Runs on every recognized source file, including Python (radon already covers
Python complexity precisely in `complexity.py`; this contributes the coarser
cross-language signal ESLint would have: length, nesting, comments, TODOs,
error-handling shape).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import BaseModel

from app.pipeline.ingestion import FileEntry

_SOURCE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".rb", ".php",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".swift", ".kt", ".scala",
}
_INDENT_BASED_EXTENSIONS = {".py"}
_LINE_COMMENT_PREFIXES = {
    ".py": "#", ".rb": "#", ".sh": "#",
    ".js": "//", ".jsx": "//", ".ts": "//", ".tsx": "//", ".java": "//", ".go": "//",
    ".rs": "//", ".c": "//", ".h": "//", ".cpp": "//", ".hpp": "//", ".cs": "//",
    ".swift": "//", ".kt": "//", ".scala": "//", ".php": "//",
}
_TODO_RE = re.compile(r"\b(TODO|FIXME|XXX)\b", re.IGNORECASE)
_TRY_RE = re.compile(r"^\s*try\s*[:{]", re.MULTILINE)
_RISKY_CALL_RE = re.compile(
    r"\b(requests\.(get|post|put|delete)|fetch\(|axios\.|urllib\.|http\.(get|Client)|"
    r"open\(|readFile|writeFile|fs\.\w+|json\.loads|JSON\.parse|yaml\.(safe_)?load|"
    r"\.execute\(|\.query\(|cursor\.)"
)


class HeuristicReport(BaseModel):
    """Cross-language length/nesting/comment/error-handling signal."""

    files_analyzed: int
    avg_file_length: float | None = None
    max_file_length: int | None = None
    longest_file: str | None = None
    avg_function_length: float | None = None
    max_nesting_depth: int | None = None
    comment_ratio: float | None = None
    todo_count: int = 0
    try_block_count: int = 0
    risky_call_site_count: int = 0
    error_handling_ratio: float | None = None
    evidence: str


def _read_text(path, max_bytes: int = 500_000) -> str | None:
    try:
        data = path.read_bytes()[:max_bytes]
    except OSError:
        return None
    return data.decode("utf-8", errors="ignore")


def _nesting_depth(lines: list[str], *, indent_based: bool) -> int:
    if indent_based:
        max_depth = 0
        for line in lines:
            stripped = line.lstrip(" ")
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(stripped)
            max_depth = max(max_depth, indent // 4)
        return max_depth

    depth = 0
    max_depth = 0
    for char in "\n".join(lines):
        if char == "{":
            depth += 1
            max_depth = max(max_depth, depth)
        elif char == "}":
            depth = max(depth, 0)
            depth -= 1
    return max_depth


# Function-length detection is genuinely a heuristic, not a parser: brace/indent
# counting has no notion of string literals or comments, so a `{` inside a
# string is counted like any other. Acceptable at this analyzer's own stated
# scope (it replaces ESLint, not matches it exactly) — but scanning to the
# real closing brace/dedent, and recognizing arrow functions, matters: a
# regex that stops at "the next function's start line" undercounts nested
# functions, and a regex with no arrow-function pattern misses the majority
# function form in modern JS/TS/React, the most common hackathon frontend.
_CONTROL_KEYWORDS = frozenset(
    {"if", "for", "while", "switch", "catch", "else", "do", "elif", "return", "new", "with"}
)
_KEYWORD_FUNC_RE = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\s+|func\s+|fn\s+)([A-Za-z_]\w*)\s*\("
)
_ARROW_FUNC_RE = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_]\w*)\s*=\s*(?:async\s*)?"
    r"\([^)]*\)\s*(?::\s*[\w<>\[\],\s]+)?\s*=>"
)
_MODIFIER_METHOD_RE = re.compile(
    r"^\s*(?:@\w+\s*)?(?:public|private|protected|static|final|override|virtual|async)\s+"
    r"(?:[\w<>\[\],.?]+\s+)*([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{?\s*$"
)
_PY_DEF_RE = re.compile(r"^(\s*)(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(")
_BRACE_LOOKAHEAD_LINES = 3


def _match_function_signature(line: str) -> str | None:
    """The function/method name this line declares (brace-language patterns), or `None`."""
    for pattern in (_KEYWORD_FUNC_RE, _ARROW_FUNC_RE, _MODIFIER_METHOD_RE):
        match = pattern.match(line)
        if match and match.group(1) not in _CONTROL_KEYWORDS:
            return match.group(1)
    return None


def _find_open_brace(lines: list[str], start: int) -> int | None:
    for idx in range(start, min(start + _BRACE_LOOKAHEAD_LINES, len(lines))):
        if "{" in lines[idx]:
            return idx
    return None


def _scan_to_matching_brace(lines: list[str], open_idx: int) -> int:
    """The index of the line where the brace opened at `open_idx` closes,
    including same-line open+close (e.g. `foo() { return 1; }`)."""
    depth = 0
    started = False
    for idx in range(open_idx, len(lines)):
        depth += lines[idx].count("{") - lines[idx].count("}")
        if depth > 0:
            started = True
        if started and depth <= 0:
            return idx
    return len(lines) - 1


def _brace_function_lengths(lines: list[str]) -> list[int]:
    """Line count for every brace-delimited function/method detected. Bodies
    aren't re-scanned for nested functions once matched — top-level function
    boundaries only."""
    lengths: list[int] = []
    i, n = 0, len(lines)
    while i < n:
        if _match_function_signature(lines[i]) is None:
            i += 1
            continue
        open_idx = _find_open_brace(lines, i)
        if open_idx is None:
            lengths.append(1)
            i += 1
            continue
        end_idx = _scan_to_matching_brace(lines, open_idx)
        lengths.append(end_idx - i + 1)
        i = end_idx + 1
    return lengths


def _python_function_lengths(lines: list[str]) -> list[int]:
    """Line count for every `def`/`async def`, indentation-delimited."""
    lengths: list[int] = []
    i, n = 0, len(lines)
    while i < n:
        match = _PY_DEF_RE.match(lines[i])
        if not match:
            i += 1
            continue
        indent = len(match.group(1))
        j = i + 1
        while j < n:
            line = lines[j]
            if line.strip() == "":
                j += 1
                continue
            if len(line) - len(line.lstrip(" ")) <= indent:
                break
            j += 1
        lengths.append(j - i)
        i += 1
    return lengths


def _function_lengths(lines: list[str], *, indent_based: bool) -> list[int]:
    return _python_function_lengths(lines) if indent_based else _brace_function_lengths(lines)


def _comment_ratio(lines: list[str], prefix: str | None) -> float | None:
    if not lines or prefix is None:
        return None
    comment_lines = sum(1 for line in lines if line.strip().startswith(prefix))
    return comment_lines / len(lines)


@dataclass
class _Accumulated:
    file_lengths: list[tuple[str, int]]
    function_lengths: list[int]
    nesting_depths: list[int]
    comment_ratios: list[float]
    todo_count: int
    try_count: int
    risky_count: int


def _accumulate(source_files: list[FileEntry]) -> _Accumulated:
    acc = _Accumulated([], [], [], [], 0, 0, 0)
    for entry in source_files:
        text = _read_text(entry.absolute_path)
        if text is None:
            continue
        lines = text.splitlines()
        suffix = entry.relative_path.suffix.lower()

        indent_based = suffix in _INDENT_BASED_EXTENSIONS
        acc.file_lengths.append((str(entry.relative_path), len(lines)))
        acc.function_lengths.extend(_function_lengths(lines, indent_based=indent_based))
        acc.nesting_depths.append(_nesting_depth(lines, indent_based=indent_based))
        ratio = _comment_ratio(lines, _LINE_COMMENT_PREFIXES.get(suffix))
        if ratio is not None:
            acc.comment_ratios.append(ratio)
        acc.todo_count += len(_TODO_RE.findall(text))
        acc.try_count += len(_TRY_RE.findall(text))
        acc.risky_count += len(_RISKY_CALL_RE.findall(text))
    return acc


def analyze_heuristics(files: list[FileEntry]) -> HeuristicReport:
    """Cross-language length/nesting/comment/TODO/error-handling signal. Never raises."""
    source_files = [f for f in files if f.relative_path.suffix.lower() in _SOURCE_EXTENSIONS]
    if not source_files:
        return HeuristicReport(files_analyzed=0, evidence="No recognized source files found for heuristic analysis.")

    acc = _accumulate(source_files)
    file_lengths, function_lengths = acc.file_lengths, acc.function_lengths
    nesting_depths, comment_ratios = acc.nesting_depths, acc.comment_ratios
    todo_count, try_count, risky_count = acc.todo_count, acc.try_count, acc.risky_count

    longest_file, max_file_length = max(file_lengths, key=lambda item: item[1])
    avg_file_length = sum(length for _, length in file_lengths) / len(file_lengths)
    avg_function_length = sum(function_lengths) / len(function_lengths) if function_lengths else None
    max_nesting_depth = max(nesting_depths) if nesting_depths else None
    comment_ratio = sum(comment_ratios) / len(comment_ratios) if comment_ratios else None
    error_handling_ratio = min(try_count / risky_count, 1.0) if risky_count else (1.0 if try_count == 0 else 1.0)

    evidence = (
        f"{len(source_files)} source file(s) analyzed. Longest: {longest_file} ({max_file_length} lines, "
        f"avg {avg_file_length:.0f}). Max nesting depth {max_nesting_depth}. "
        f"{todo_count} TODO/FIXME marker(s). {try_count} try block(s) against {risky_count} risky call site(s)."
    )

    return HeuristicReport(
        files_analyzed=len(source_files),
        avg_file_length=round(avg_file_length, 1),
        max_file_length=max_file_length,
        longest_file=longest_file,
        avg_function_length=round(avg_function_length, 1) if avg_function_length is not None else None,
        max_nesting_depth=max_nesting_depth,
        comment_ratio=round(comment_ratio, 3) if comment_ratio is not None else None,
        todo_count=todo_count,
        try_block_count=try_count,
        risky_call_site_count=risky_count,
        error_handling_ratio=round(error_handling_ratio, 3),
        evidence=evidence,
    )
