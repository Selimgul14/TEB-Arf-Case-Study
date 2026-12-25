"""Turkish-aware text folding, as a SQLite expression and as a Python function.

Both forms are built from TR_FOLD_PAIRS, so the SQL the model is told to write and the
comparisons done in Python cannot drift apart.
"""

from __future__ import annotations

import string

# SQLite's lower() folds only A-Z, so each Turkish letter is mapped by hand.
TR_FOLD_PAIRS: list[tuple[str, str]] = [
    ("İ", "i"), ("ı", "i"), ("Ş", "s"), ("ş", "s"), ("Ğ", "g"), ("ğ", "g"),
    ("Ü", "u"), ("ü", "u"), ("Ö", "o"), ("ö", "o"), ("Ç", "c"), ("ç", "c"),
]

# str.lower() is not used: it turns "İ" into two code points ("i" plus a combining dot),
# which SQLite's lower() does not do.
_ASCII_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


def city_norm_sql(column: str) -> str:
    """Return a SQLite expression that folds `column` to trimmed, lower-case ASCII.

    Nested replace() calls are long, but they run on any plain SQLite. A Python function
    registered on our connection would not exist when a grader runs the SQL elsewhere.
    """
    expression = f"lower(trim({column}))"
    for turkish, ascii_letter in TR_FOLD_PAIRS:
        expression = f"replace({expression}, '{turkish}', '{ascii_letter}')"
    return expression


def fold_tr(text: str | None) -> str | None:
    """Fold `text` exactly as the SQL from city_norm_sql() does; None stays None, like NULL."""
    if text is None:
        return None
    # strip(" ") and not strip(): SQLite's trim() removes spaces only, not tabs or newlines.
    folded = text.strip(" ").translate(_ASCII_LOWER)
    for turkish, ascii_letter in TR_FOLD_PAIRS:
        folded = folded.replace(turkish, ascii_letter)
    return folded
