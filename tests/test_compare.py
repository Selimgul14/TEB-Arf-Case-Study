"""Row comparison: strict on values, forgiving only about layout, order and spelling of labels."""

from __future__ import annotations

import pytest

from eval.compare import match

MONTHS = [["2025-01", 10.0], ["2025-02", 20.5]]


def test_identical_rows_are_exact():
    assert match(MONTHS, [list(row) for row in MONTHS], ordered=True) == "exact"


@pytest.mark.parametrize(
    ("actual", "expected_result"),
    [(100.004, "exact"), (100.01, "exact"), (100.02, "none"), (100, "exact")],
)
def test_numbers_match_within_one_kurus(actual, expected_result):
    assert match([[100.0]], [[actual]], ordered=False) == expected_result


def test_float_noise_does_not_break_the_tolerance():
    # The two differ by one kuruş, which floating point stores as slightly more than 0.01.
    assert match([[903496.39]], [[903496.40]], ordered=False) == "exact"


def test_row_order_matters_only_when_asked():
    swapped = MONTHS[::-1]
    assert match(MONTHS, swapped, ordered=False) == "exact"
    assert match(MONTHS, swapped, ordered=True) == "none"


def test_extra_column_and_swapped_columns_match_on_values():
    assert match([[107]], [[107, "aktif"]], ordered=False) == "values"
    assert match([["2025-01", 10.0]], [[10.0, "2025-01"]], ordered=False) == "values"
    assert match(MONTHS, [[20.5, "2025-02"], [10.0, "2025-01"]], ordered=False) == "values"


def test_a_missing_column_is_not_a_match():
    assert match([["Moda", 276]], [["Moda"]], ordered=False) == "none"


def test_labels_match_across_turkish_letters_case_and_spaces():
    assert match([["İstanbul", 5]], [["istanbul", 5]], ordered=False) == "exact"
    assert match([["İstanbul", 5]], [[" ISTANBUL", 5]], ordered=False) == "exact"


@pytest.mark.parametrize("actual", [None, [], [[1], [1]], [["1"]], [[None]], [[True]]])
def test_missing_rows_and_wrong_types_do_not_match(actual):
    assert match([[1]], actual, ordered=False) == "none"


def test_null_cells_compare_and_sort_next_to_other_types():
    expected = [[None, 1], ["ankara", 2], ["izmir", None]]
    assert match(expected, expected[::-1], ordered=False) == "exact"
    mixed = [[None], [5], ["ankara"]]                   # three types in one column
    assert match(mixed, mixed[::-1], ordered=False) == "exact"
    assert match([[None]], [[0]], ordered=False) == "none"


def test_two_empty_results_are_exact_and_one_is_not():
    assert match([], [], ordered=True) == "exact"
    assert match([], [[0]], ordered=False) == "none"


def test_very_wide_results_are_not_searched():
    assert match([[1]], [[9, 9, 9, 9, 9, 1]], ordered=False) == "values"
    assert match([[1]], [[9, 9, 9, 9, 9, 9, 1]], ordered=False) == "none"
