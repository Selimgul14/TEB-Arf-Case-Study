"""Turkish number formatting, result tables, the fallback answer and the number check.

Pure functions. Numbers are formatted here and not by the model, which can transpose digits.
"""

from __future__ import annotations

import re

from nl2sql import messages

# Python writes 7,658,155.47 and Turkish writes 7.658.155,47: the two marks change places.
_SWAP_MARKS = str.maketrans(",.", ".,")

_FALLBACK_ROWS = 10


def format_number_tr(value: object) -> str:
    """Format one cell the Turkish way: 7658155.47 becomes 7.658.155,47."""
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:,.2f}".translate(_SWAP_MARKS)
    # An integer stays as it is: it may be an id or a year, and 2.025 is not a year.
    return str(value)


def format_table(columns: list[str], rows: list[list], limit: int) -> str:
    """Render at most `limit` rows as text for the answer prompt."""
    lines = [" | ".join(columns)]
    lines += [" | ".join(map(format_number_tr, row)) for row in rows[:limit]]
    if len(rows) > limit:
        lines.append(f"... (toplam {len(rows)} satır)")
    return "\n".join(lines)


def fallback_answer(columns: list[str], rows: list[list]) -> str:
    """Build a plain Turkish answer from the rows, without the model."""
    # A total over no matching records is one empty cell, not an empty result.
    if rows in ([], [[None]]):
        return messages.NO_ROWS
    if len(rows) == 1 and len(columns) == 1:
        return messages.RESULT_VALUE.format(value=format_number_tr(rows[0][0]))
    shown = [
        ", ".join(f"{column}: {format_number_tr(cell)}" for column, cell in zip(columns, row))
        for row in rows[:_FALLBACK_ROWS]
    ]
    if len(rows) > _FALLBACK_ROWS:
        shown.append("...")
    return messages.RESULT_ROWS.format(n=len(rows), rows="; ".join(shown))


def number_appears_in(value: object, text: str) -> bool:
    """Say whether a result number is present in the model's sentence.

    Only digits are compared, so the model may write 1200.0 as "1.200", "1.200,00" or "1200".
    This catches a transposed or rounded number. It is deliberately simple and has one blind
    spot: the right digits inside a longer number, 107 in "1.107", also pass.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return True                             # nothing to check
    if isinstance(value, float):
        two_decimals = f"{abs(value):.2f}"
        accepted = [two_decimals, two_decimals.rstrip("0").rstrip(".")]
    else:
        accepted = [str(abs(value))]
    digits_joined = re.sub(r"(?<=\d)[.,\s](?=\d)", "", text)
    return any(number.replace(".", "") in digits_joined for number in accepted)
