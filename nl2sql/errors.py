"""Exceptions that cross module boundaries. Frozen after WP-01."""

from __future__ import annotations

from typing import Literal

GuardReason = Literal["empty", "not_select", "multiple_statements", "write"]
QueryErrorKind = Literal["sql_error", "timeout", "forbidden", "pii"]
LLMErrorKind = Literal["unavailable", "quota", "bad_response"]


class NL2SQLError(Exception):
    """Base class, so callers can catch everything this package raises."""


class ConfigError(NL2SQLError):
    """A missing API key, a missing database file, or a bad setting.

    The message is Turkish and is shown to the user as it is.
    """


class GuardError(NL2SQLError):
    """The static guard rejected a SQL string before it reached the database."""

    def __init__(self, reason: GuardReason, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


class QueryError(NL2SQLError):
    """The database refused or failed to run a statement."""

    def __init__(self, kind: QueryErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class LLMError(NL2SQLError):
    """The model could not be reached, ran out of quota, or replied with something unusable."""

    def __init__(self, kind: LLMErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind
