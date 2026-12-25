"""Static SQL check: accept one SELECT or WITH statement, reject everything else. (WP-02)"""

from __future__ import annotations


def check_sql(sql: str | None) -> str:
    """Return the cleaned statement ready to execute, or raise GuardError."""
    raise NotImplementedError("WP-02")
