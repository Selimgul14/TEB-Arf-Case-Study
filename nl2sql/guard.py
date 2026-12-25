"""Static SQL check: accept one SELECT or WITH statement, reject everything else.

This is text matching, so it is a courtesy filter and not the security boundary: it gives the
pipeline a precise reason without touching the database. A statement that slips past it is
still stopped by the read-only connection and the authorizer in executor.py.
"""

from __future__ import annotations

import re
import string

from nl2sql.errors import GuardError

_READ_START = re.compile(r"\s*(SELECT|WITH)\b", re.IGNORECASE)

# \b keeps columns such as updated_at legal. REPLACE counts only as REPLACE INTO, because
# replace(...) is an ordinary text function that the city normalisation calls twelve times.
_WRITE_KEYWORD = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX"
    r"|REPLACE\s+INTO)\b",
    re.IGNORECASE,
)


def check_sql(sql: str | None) -> str:
    """Return the cleaned statement ready to execute, or raise GuardError."""
    statement = _clean(sql or "")
    code = _blank_out_text(statement)
    if not code.strip():
        raise GuardError("empty")
    if ";" in code:
        raise GuardError("multiple_statements", "only one statement is allowed")
    # Checked before the first word, so that EXPLAIN DELETE is reported as a write. The
    # pipeline answers a write with the read-only message and never asks for a repair.
    write = _WRITE_KEYWORD.search(code)
    if write:
        raise GuardError("write", write.group())
    if not _READ_START.match(code):
        raise GuardError("not_select", "the statement must start with SELECT or WITH")
    return statement


def _clean(sql: str) -> str:
    """Drop a Markdown code fence, surrounding whitespace and trailing semicolons."""
    # Models often wrap SQL in ```sql ... ``` even when asked for plain SQL.
    text = re.sub(r"^```\w*\s*\n", "", sql.strip()).removesuffix("```")
    return text.lstrip().rstrip(";" + string.whitespace)


def _blank_out_text(sql: str) -> str:
    """Replace the contents of literals, quoted identifiers and comments with spaces.

    What is left is code, so WHERE reason = 'delete; drop' does not look like a write. A
    literal or comment that is never closed runs to the end of the string.
    """
    state = "code"
    kept: list[str] = []
    position = 0
    while position < len(sql):
        char = sql[position]
        pair = sql[position : position + 2]
        step = 1
        keep = " "
        if state == "code":
            if pair == "--":
                state, step = "line_comment", 2
            elif pair == "/*":
                state, step = "block_comment", 2
            else:
                keep = char
                if char == "'":
                    state = "string"
                elif char == '"':
                    state = "identifier"
        # An escaped quote ('') needs no case of its own: it closes the literal, and the
        # second quote opens it again at once.
        elif state == "string" and char == "'":
            state, keep = "code", char
        elif state == "identifier" and char == '"':
            state, keep = "code", char
        elif state == "line_comment" and char == "\n":
            state = "code"
        elif state == "block_comment" and pair == "*/":
            state, step = "code", 2
        kept.append(keep)
        position += step
    return "".join(kept)
