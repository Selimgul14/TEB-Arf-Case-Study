"""Run SQL on a connection that can only read, and only within limits. (WP-02)"""

from __future__ import annotations

from nl2sql.types import QueryResult


class Database:
    """A SQLite database opened read-only, with an authorizer, a timeout and a row cap."""

    def __init__(self, path: str, *, max_rows: int, timeout_s: float) -> None:
        """Open the database file, or raise ConfigError when it does not exist."""
        raise NotImplementedError("WP-02")

    def run(self, sql: str) -> QueryResult:
        """Execute one statement and return its rows, or raise QueryError."""
        raise NotImplementedError("WP-02")

    def close(self) -> None:
        """Close the connection."""
        raise NotImplementedError("WP-02")
