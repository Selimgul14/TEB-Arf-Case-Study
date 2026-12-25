"""Decide whether the rows a query returned are the rows we expected."""

from __future__ import annotations

from itertools import permutations
from typing import Any

from nl2sql.turkish import fold_tr

# At most 0.01 apart, plus a hair: 903496.40 - 903496.39 is 0.01000000001 in floating point.
TOLERANCE = 0.01 + 1e-6

# Trying every column choice grows factorially: 6 columns give at most 720, 10 would give 3.6 million.
MAX_COLUMNS = 6


def _is_number(cell: Any) -> bool:
    return isinstance(cell, (int, float)) and not isinstance(cell, bool)


def _cells_equal(expected: Any, actual: Any) -> bool:
    if _is_number(expected) and _is_number(actual):
        return abs(expected - actual) <= TOLERANCE
    if isinstance(expected, str) and isinstance(actual, str):
        return fold_tr(expected) == fold_tr(actual)     # "İstanbul" and "istanbul" are one label
    # None against None, or two different types. 1 and "1" differ: a wrong type is a wrong answer.
    return type(expected) is type(actual) and expected == actual


def _sort_key(row: list) -> list[tuple]:
    """Order rows the same way on both sides. The leading digit keeps types from being compared."""
    key: list[tuple] = []
    for cell in row:
        if cell is None:
            key.append((0,))
        elif _is_number(cell):
            key.append((1, round(cell, 2)))
        else:
            key.append((2, fold_tr(str(cell))))
    return key


def _is_exact(expected: list[list], actual: list[list], ordered: bool) -> bool:
    if len(expected) != len(actual):
        return False
    if not ordered:
        expected, actual = sorted(expected, key=_sort_key), sorted(actual, key=_sort_key)
    return all(
        len(expected_row) == len(actual_row) and all(map(_cells_equal, expected_row, actual_row))
        for expected_row, actual_row in zip(expected, actual)
    )


def match(expected: list[list], actual: list[list] | None, ordered: bool) -> str:
    """Return "exact", "values" or "none".

    "exact" is what a strict automated grader accepts. "values" forgives extra or swapped
    columns but still requires every expected value, so it separates a different layout from a
    wrong number.
    """
    if actual is None:
        return "none"
    if _is_exact(expected, actual, ordered):
        return "exact"
    if not expected or len(expected) != len(actual) or len(actual[0]) > MAX_COLUMNS:
        return "none"
    for columns in permutations(range(len(actual[0])), len(expected[0])):
        chosen = [[row[index] for index in columns] for row in actual]
        if _is_exact(expected, chosen, ordered):
            return "values"
    return "none"
