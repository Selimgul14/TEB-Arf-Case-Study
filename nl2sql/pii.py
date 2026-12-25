"""E-mail masking for rows and for the final text.

The last line of defence, for text the database's own check never sees: an address the model
composes from a customer's name, or one stored inside a product description. It masks too much
on purpose: a masked support address costs nothing, a leaked customer address does.
"""

from __future__ import annotations

import re

from nl2sql import messages

# {1,64} is the longest local part an address may have. With an open-ended + the search takes
# quadratic time on a long text without "@", and one cell can hold a million characters.
EMAIL_PATTERN = re.compile(r"[\w.+%-]{1,64}@[\w-]+(?:\.[\w-]+)+")


def scrub_text(text: str) -> str:
    """Replace every e-mail address in the text with messages.EMAIL_MASK."""
    return EMAIL_PATTERN.sub(messages.EMAIL_MASK, text)


def scrub_rows(rows: list[list]) -> list[list]:
    """Return a copy of the rows with e-mail addresses masked in text cells."""
    return [[scrub_text(cell) if isinstance(cell, str) else cell for cell in row] for row in rows]


def contains_email(value: object) -> bool:
    """Say whether an e-mail address appears anywhere inside a nested value."""
    if isinstance(value, str):
        return EMAIL_PATTERN.search(value) is not None
    if isinstance(value, dict):
        return any(contains_email(item) for pair in value.items() for item in pair)
    if isinstance(value, (list, tuple)):
        return any(contains_email(item) for item in value)
    return False
