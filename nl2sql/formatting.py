"""Turkish number formatting, result tables, fallback answer and number check. (WP-05)"""

from __future__ import annotations


def format_number_tr(value: object) -> str:
    """Format one cell the Turkish way: 7658155.47 becomes 7.658.155,47."""
    raise NotImplementedError("WP-05")


def format_table(columns: list[str], rows: list[list], limit: int) -> str:
    """Render at most `limit` rows as text for the answer prompt."""
    raise NotImplementedError("WP-05")


def fallback_answer(columns: list[str], rows: list[list]) -> str:
    """Build a plain Turkish answer from the rows, without the model."""
    raise NotImplementedError("WP-05")


def number_appears_in(value: object, text: str) -> bool:
    """Say whether a result number is present in the model's sentence."""
    raise NotImplementedError("WP-05")
