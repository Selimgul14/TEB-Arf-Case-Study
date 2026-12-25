"""Every example teaches SQL that runs, gives the right number, and follows our own rules."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from nl2sql.fewshot import EXAMPLES, select_examples
from nl2sql.prompts import CITY_LABEL_SQL

# Expected rows on the dev database, in the order of the bank. They were recomputed without SQL,
# in plain Python over the raw table rows, and matched before they were written here.
EXPECTED_ROWS = [
    [(4240.6,)],
    [("Bilgisayar", 116502.95)],
    [(9,)],
    [("İstanbul", 146), ("Ankara", 61), ("İzmir", 37)],
    [("Çaydanlık X", 134468.33), ("Tava Seti Plus", 129873.96),
     ("Çerçeve Seti Classic", 123057.43)],
    [("Elektronik", 104925.12), ("Moda", 56594.5), ("Ev & Yaşam", 29991.25),
     ("Kozmetik", 17429.74), ("Kitap", 11066.86)],
    [("Ayakkabı", 25.78), ("Kadın Giyim", 18.0), ("Erkek Giyim", 17.19), ("Dekorasyon", 8.7),
     ("Aksesuar", 8.44), ("Telefon", 5.88), ("Mutfak", 4.51), ("Bilgisayar", 4.44),
     ("Kozmetik", 3.53), ("Kitap", 1.76)],
    [("Kuponlu", 2470.19), ("Kuponsuz", 2989.84)],
    [("Pazartesi", 359), ("Salı", 381), ("Çarşamba", 396), ("Perşembe", 382), ("Cuma", 387),
     ("Cumartesi", 463), ("Pazar", 482)],
    [(421, "Esra Koç", 56986.53), (425, "Elif Erdoğan", 55796.01), (91, "Fatma Koç", 50087.81)],
    [],             # an invented name; the test below gives it to real customers
    [(7.4,)],
    [("Dizüstü Bilgisayar X",), ("Oyuncu Laptopu Max",)],
]

every_example = pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e.question)


def run_read_only(path: str, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True)) as connection:
        return connection.execute(sql).fetchall()


# --- the bank ---


def test_bank_has_at_least_ten_different_questions():
    questions = [example.question for example in EXAMPLES]
    assert len(questions) >= 10
    assert len(set(questions)) == len(questions)


@pytest.mark.parametrize(
    ("example", "expected"),
    list(zip(EXAMPLES, EXPECTED_ROWS, strict=True)),
    ids=[example.question for example in EXAMPLES],
)
def test_example_gives_the_verified_result_on_the_dev_database(example, expected, dev_db_path):
    assert run_read_only(dev_db_path, example.sql) == expected


def test_results_do_not_change_when_every_return_is_split_in_two(db_copy):
    """The schema allows several returns per order line; the dev data has none. A query that
    joins returns carelessly is right on the dev database and wrong on the hidden one."""
    with closing(sqlite3.connect(db_copy)) as connection:
        connection.execute("UPDATE returns SET refund_amount = refund_amount / 2")
        connection.execute(
            "INSERT INTO returns SELECT return_id + 1000000, order_item_id, return_date,"
            " quantity, reason, refund_amount FROM returns"
        )
        connection.commit()
    for example, expected in zip(EXAMPLES, EXPECTED_ROWS, strict=True):
        assert run_read_only(db_copy, example.sql) == expected, example.question


def test_customers_who_share_a_name_are_not_added_together(db_copy):
    example = next(e for e in EXAMPLES if "Defne Aksoy" in e.question)
    with closing(sqlite3.connect(db_copy)) as connection:
        def ids(condition: str, limit: int) -> list[int]:
            rows = connection.execute(
                f"SELECT customer_id FROM customers c WHERE {condition} EXISTS"
                f" (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id) LIMIT {limit}"
            )
            return [row[0] for row in rows]

        namesakes = sorted(ids("", 2) + ids("NOT", 1))      # two with orders, one without
        connection.executemany(
            "UPDATE customers SET full_name = 'Defne Aksoy' WHERE customer_id = ?",
            [(customer_id,) for customer_id in namesakes],
        )
        connection.commit()
        spent = dict.fromkeys(namesakes, 0.0)
        for customer_id, quantity, price, discount in connection.execute(
            "SELECT customer_id, quantity, unit_price, discount_amount FROM orders"
            " JOIN order_items USING (order_id) WHERE status <> 'cancelled'"
        ):
            if customer_id in spent:
                spent[customer_id] += quantity * price - discount
    expected = [(customer_id, "Defne Aksoy", round(spent[customer_id], 2)) for customer_id in namesakes]
    assert run_read_only(db_copy, example.sql) == expected
    assert 0.0 in spent.values()                            # the customer without orders is there


@every_example
def test_example_is_one_plain_select(example):
    assert re.match(r"(SELECT|WITH)\b", example.sql)
    assert ";" not in example.sql
    assert "SELECT *" not in example.sql
    assert "email" not in example.sql.lower()


@every_example
def test_every_use_of_order_ts_is_shifted_to_turkiye_time(example):
    assert example.sql.count("order_ts") == example.sql.count("order_ts, '+3 hours')")


def test_city_example_uses_the_label_the_prompt_teaches():
    """prompts.py and fewshot.py may not import each other, so this keeps their copies equal."""
    assert any(CITY_LABEL_SQL in example.sql for example in EXAMPLES)


# --- selection ---


def test_zero_or_a_large_k_selects_the_whole_bank_in_order():
    assert select_examples("Kaç ürün var?", 0) == EXAMPLES
    assert select_examples("Kaç ürün var?", 99) == EXAMPLES


def test_negative_k_selects_nothing():
    assert select_examples("Kaç ürün var?", -1) == []


def test_the_most_similar_example_comes_first():
    selected = select_examples("İzmir'de kaç müşteri var?", 3)
    assert len(selected) == 3
    assert "İzmir" in selected[0].question
    assert selected == select_examples("İzmir'de kaç müşteri var?", 3)


def test_similarity_ignores_case_and_turkish_letters():
    assert select_examples("HIC SATILMAMIS URUNLER HANGILERI", 1)[0].question == (
        "Hiç satılmamış ürünler hangileri?"
    )


def test_a_question_too_short_for_trigrams_falls_back_to_bank_order():
    assert select_examples("?", 2) == EXAMPLES[:2]
