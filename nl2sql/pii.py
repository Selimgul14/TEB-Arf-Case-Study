"""E-mail masking for rows and for the final text. (WP-02)"""

from __future__ import annotations


def scrub_text(text: str) -> str:
    """Replace every e-mail address in the text with messages.EMAIL_MASK."""
    raise NotImplementedError("WP-02")


def scrub_rows(rows: list[list]) -> list[list]:
    """Return a copy of the rows with e-mail addresses masked in text cells."""
    raise NotImplementedError("WP-02")


def contains_email(value: object) -> bool:
    """Say whether an e-mail address appears anywhere inside a nested value."""
    raise NotImplementedError("WP-02")
