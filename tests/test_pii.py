"""E-mail masking: the last check on rows and on the final text."""

from __future__ import annotations

import time

import pytest

from nl2sql.messages import EMAIL_MASK
from nl2sql.pii import contains_email, scrub_rows, scrub_text


@pytest.mark.parametrize(
    ("text", "scrubbed"),
    [
        ("kerem.yilmaz@example.com", EMAIL_MASK),
        ("Adresi kerem.yilmaz@example.com.", f"Adresi {EMAIL_MASK}."),
        ("a@example.com, b+c@mail.example.com.tr", f"{EMAIL_MASK}, {EMAIL_MASK}"),
        ("şükrü.çağlayan@example.com", EMAIL_MASK),
        ("KEREM_YILMAZ-85@EXAMPLE.COM", EMAIL_MASK),
    ],
)
def test_addresses_are_masked(text, scrubbed):
    assert scrub_text(text) == scrubbed


@pytest.mark.parametrize("text", ["", "Mart ayında 199 sipariş verildi.", "3 @ 5 TL", "@kuzey"])
def test_text_without_an_address_is_unchanged(text):
    assert scrub_text(text) == text


def test_only_text_cells_of_rows_are_masked():
    rows = [["Destek: destek@example.com", 3, 2.5, None], ["İzmir", 0, 0.0, None]]

    assert scrub_rows(rows) == [[f"Destek: {EMAIL_MASK}", 3, 2.5, None], ["İzmir", 0, 0.0, None]]


def test_scrub_rows_leaves_its_input_alone():
    rows = [["a@example.com"]]

    scrub_rows(rows)

    assert rows == [["a@example.com"]]


@pytest.mark.parametrize(
    "value",
    [
        "a@example.com",
        {"answer": "Tamam", "rows": [["Ada", 1], ["Can", "a@example.com"]]},
        {"a@example.com": 1},
        (1, None, ["a@example.com"]),
    ],
)
def test_an_address_is_found_inside_nested_values(value):
    assert contains_email(value)


@pytest.mark.parametrize("value", [None, 5, 2.5, "3 @ 5 TL", {"rows": [["Ada", 1]]}, []])
def test_values_without_an_address_are_clean(value):
    assert not contains_email(value)


def test_a_huge_cell_without_an_address_is_scrubbed_quickly():
    # The largest cell the executor returns. An unbounded pattern rescans the rest of the text
    # from every position: it took 0.24 s for 10,000 characters and 3.9 s for 40,000.
    text = "x" * 1_000_000
    started = time.perf_counter()

    assert scrub_text(text) == text
    assert time.perf_counter() - started < 5
