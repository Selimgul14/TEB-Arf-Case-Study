"""Run SQL on a connection that can only read, and only within limits.

Two independent mechanisms stop a write: the file is opened read-only, and an authorizer
refuses every action that is not a read. The authorizer is the real boundary, because SQLite
calls it from the same parser that compiles the statement, so the check and the database
cannot disagree about what the text means. Neither relies on the static check in guard.py.
"""

from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from nl2sql import messages
from nl2sql.errors import ConfigError, QueryError, QueryErrorKind
from nl2sql.types import QueryResult

# An allow-list: an action SQLite adds in a future version is denied until someone allows it.
_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}
_PROTECTED_COLUMNS = {("customers", "email")}
_BLOCKED_FUNCTIONS = {"load_extension"}     # it would run native code from a file

# SQLite does not report a column to the authorizer when a join matches on it by name, and
# "customers a FULL JOIN customers b USING (email)" then returns the addresses. Such a join
# needs the word USING before the column's name, or NATURAL before JOIN. SQLite has no way to
# spell a word differently, so searching the raw text cannot miss one. It may refuse a
# harmless query; the model is then asked to write the join with ON.
_UNREPORTED_EMAIL_READ = re.compile(r"using.*email|natural.*join", re.IGNORECASE | re.DOTALL)

# No single value needs more than 1 MB here; the limit stops a query from building a huge one.
_MAX_VALUE_BYTES = 1_000_000
# How often SQLite asks whether time is up, in steps of its virtual machine (well under 1 ms).
_STEPS_BETWEEN_DEADLINE_CHECKS = 10_000


class Database:
    """A SQLite database that can only be read, and only within limits."""

    def __init__(self, path: str, *, max_rows: int, timeout_s: float) -> None:
        """Open the database file, or raise ConfigError when it does not exist."""
        # Checked first because SQLite's own error does not name the file.
        if not Path(path).is_file():
            raise ConfigError(messages.DB_NOT_FOUND.format(path=path))
        self._max_rows = max_rows
        self._timeout_s = timeout_s
        self._deadline: float | None = None
        self._timed_out = False
        self._denied: QueryErrorKind | None = None

        # as_uri() escapes spaces and Turkish letters in the path.
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        self._connection = sqlite3.connect(uri, uri=True)
        # mode=ro protects this file only; query_only also refuses temporary tables. It is set
        # before the authorizer, which denies PRAGMA from then on, so no query can undo it.
        self._connection.execute("PRAGMA query_only = ON")
        self._connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, _MAX_VALUE_BYTES)
        self._connection.set_authorizer(self._authorize)
        self._connection.set_progress_handler(
            self._deadline_passed, _STEPS_BETWEEN_DEADLINE_CHECKS
        )

    def run(self, sql: str) -> QueryResult:
        """Execute one statement and return its rows, or raise QueryError."""
        if _UNREPORTED_EMAIL_READ.search(sql):
            raise QueryError(
                "pii",
                "NATURAL JOIN and USING (email) are prohibited because they can read "
                "customers.email; write the join with ON",
            )
        self._denied = None
        self._timed_out = False
        # perf_counter() and not monotonic(): on Windows before Python 3.13 the latter moves in
        # steps of 16 ms, which is longer than most of these queries take.
        started = time.perf_counter()
        self._deadline = started + self._timeout_s
        try:
            cursor = self._connection.execute(sql)
            # Inside the try because SQLite does most of the work while rows are fetched. One
            # row more than the cap shows whether anything was cut.
            fetched = cursor.fetchmany(self._max_rows + 1)
        # Python 3.11 raises sqlite3.Warning, not an Error, for two statements in one string.
        except (sqlite3.Error, sqlite3.Warning) as error:
            raise QueryError(self._error_kind(error), str(error)) from error
        finally:
            self._deadline = None
        return QueryResult(
            columns=[column[0] for column in cursor.description or []],
            rows=[[_json_safe(cell) for cell in row] for row in fetched[: self._max_rows]],
            truncated=len(fetched) > self._max_rows,
            seconds=time.perf_counter() - started,
        )

    def close(self) -> None:
        """Close the connection."""
        self._connection.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _authorize(
        self,
        action: int,
        arg1: str | None,
        arg2: str | None,
        database: str | None,
        source: str | None,
    ) -> int:
        """Decide one action. SQLite calls this while it compiles a statement, before it runs.

        For a read, arg1 is the table and arg2 the column; for a function, arg2 is its name.
        The reason is recorded because SQLite's own wording differs from case to case.
        """
        if action not in _ALLOWED_ACTIONS:
            self._denied = "forbidden"
            return sqlite3.SQLITE_DENY
        name1, name2 = (arg1 or "").lower(), (arg2 or "").lower()
        if action == sqlite3.SQLITE_FUNCTION and name2 in _BLOCKED_FUNCTIONS:
            self._denied = "forbidden"
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ and (name1, name2) in _PROTECTED_COLUMNS:
            # DENY and not IGNORE: IGNORE would read the column as NULL, so "how many customers
            # use Gmail?" would silently answer 0.
            self._denied = "pii"
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    def _deadline_passed(self) -> int:
        """Tell SQLite to stop (1) once the running query is out of time."""
        if self._deadline is not None and time.perf_counter() > self._deadline:
            self._timed_out = True
            return 1
        return 0

    def _error_kind(self, error: Exception) -> QueryErrorKind:
        """Classify a failed query, so the pipeline knows whether to repair, refuse or give up."""
        if self._timed_out:
            return "timeout"
        if self._denied:
            return self._denied
        # Reached only if the authorizer let a write through and the read-only file stopped it.
        if "readonly database" in str(error):
            return "forbidden"
        return "sql_error"


def _json_safe(cell: Any) -> Any:
    """Turn a BLOB into text, so that a result can always be written as JSON."""
    return cell if cell is None or isinstance(cell, (int, float, str)) else str(cell)
