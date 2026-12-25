"""The variant database has the dev schema, is reproducible, and contains every planted case."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from eval.make_variant_db import BOUNDARY_TIMESTAMPS, CITIES, COUPONS, INJECTION_TEXT, build
from tests.conftest import sha256_of


def query(path: str | Path, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute(sql).fetchall()


@pytest.fixture
def variant_path(tmp_path: Path, dev_db_path: str) -> Path:
    path = tmp_path / "variant.db"
    build(path, seed=7, schema_from=dev_db_path)
    return path


def test_schema_equals_the_dev_schema(variant_path, dev_db_path):
    sql = "SELECT type, name, sql FROM sqlite_master ORDER BY name"

    def normalised(path):
        return [(kind, name, " ".join(text.split())) for kind, name, text in query(path, sql)]

    assert normalised(variant_path) == normalised(dev_db_path)


def test_same_seed_gives_the_same_file_and_another_seed_does_not(tmp_path, dev_db_path):
    hashes = []
    for name, seed in [("a.db", 7), ("b.db", 7), ("c.db", 8)]:
        build(tmp_path / name, seed, dev_db_path)
        hashes.append(sha256_of(tmp_path / name))
    assert hashes[0] == hashes[1] != hashes[2]


def test_the_schema_source_is_never_overwritten(db_copy):
    before = sha256_of(db_copy)
    with pytest.raises(ValueError):
        build(db_copy, seed=7, schema_from=db_copy)
    assert sha256_of(db_copy) == before


def test_no_id_is_shared_with_the_dev_database(variant_path, dev_db_path):
    for table, key in [
        ("customers", "customer_id"), ("products", "product_id"), ("orders", "order_id"),
        ("order_items", "order_item_id"), ("returns", "return_id"),
    ]:
        sql = f"SELECT {key} FROM {table}"
        assert not set(query(variant_path, sql)) & set(query(dev_db_path, sql)), table


def test_foreign_keys_are_consistent(variant_path):
    assert query(variant_path, "PRAGMA foreign_key_check") == []


# Each query counts rows showing one planted case; it must find at least one.
PLANTED_CASES = {
    "order placed in UTC 2024 but Türkiye 2025":
        "SELECT COUNT(*) FROM orders WHERE strftime('%Y', order_ts) = '2024'"
        " AND strftime('%Y', order_ts, '+3 hours') = '2025'",
    "order placed in UTC 2025 but Türkiye 2026":
        "SELECT COUNT(*) FROM orders WHERE strftime('%Y', order_ts) = '2025'"
        " AND strftime('%Y', order_ts, '+3 hours') = '2026'",
    "category at depth 3":
        "SELECT COUNT(*) FROM categories c JOIN categories p ON p.category_id = c.parent_id"
        " WHERE p.parent_id IS NOT NULL",
    "top-level category with products attached directly":
        "SELECT COUNT(*) FROM products JOIN categories USING (category_id) WHERE parent_id IS NULL",
    "mid-level category with both products and children":
        "SELECT COUNT(*) FROM categories c WHERE c.parent_id IS NOT NULL"
        " AND EXISTS (SELECT 1 FROM products p WHERE p.category_id = c.category_id)"
        " AND EXISTS (SELECT 1 FROM categories k WHERE k.parent_id = c.category_id)",
    "order line with several returns":
        "SELECT COUNT(*) FROM (SELECT 1 FROM returns GROUP BY order_item_id HAVING COUNT(*) >= 2)",
    "return on a cancelled order":
        "SELECT COUNT(*) FROM returns JOIN order_items USING (order_item_id)"
        " JOIN orders USING (order_id) WHERE status = 'cancelled'",
    "NULL city": "SELECT COUNT(*) FROM customers WHERE city IS NULL",
    "empty-string city": "SELECT COUNT(*) FROM customers WHERE city = ''",
    "empty-string coupon": "SELECT COUNT(*) FROM orders WHERE coupon_code = ''",
    "deleted customer with orders":
        "SELECT COUNT(*) FROM orders JOIN customers USING (customer_id) WHERE is_deleted = 1",
    "customer whose only orders are cancelled":
        "SELECT COUNT(*) FROM (SELECT 1 FROM orders GROUP BY customer_id"
        " HAVING SUM(status <> 'cancelled') = 0)",
    "customer who never ordered":
        "SELECT COUNT(*) FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)",
    "inactive product with sales":
        "SELECT COUNT(*) FROM order_items JOIN products USING (product_id) WHERE is_active = 0",
    "active product never sold":
        "SELECT COUNT(*) FROM products WHERE is_active = 1"
        " AND product_id NOT IN (SELECT product_id FROM order_items)",
    "deleted customer who never ordered":
        "SELECT COUNT(*) FROM customers WHERE is_deleted = 1"
        " AND customer_id NOT IN (SELECT customer_id FROM orders)",
    "inactive product among the most expensive":
        "SELECT COUNT(*) FROM (SELECT is_active FROM products ORDER BY list_price DESC LIMIT 3)"
        " WHERE is_active = 0",
    "duplicate full name":
        "SELECT COUNT(*) FROM (SELECT 1 FROM customers GROUP BY full_name HAVING COUNT(*) > 1)",
    "e-mail address in a description": "SELECT COUNT(*) FROM products WHERE description LIKE '%@%'",
}


@pytest.mark.parametrize("sql", PLANTED_CASES.values(), ids=PLANTED_CASES.keys())
def test_planted_case_is_present(variant_path, sql):
    assert query(variant_path, sql)[0][0] >= 1


def test_every_planted_value_is_present_and_new(variant_path, dev_db_path):
    timestamps = {row[0] for row in query(variant_path, "SELECT order_ts FROM orders")}
    assert set(BOUNDARY_TIMESTAMPS) <= timestamps

    cities = {row[0] for row in query(variant_path, "SELECT city FROM customers")}
    assert cities == set(CITIES)

    coupons = "SELECT DISTINCT coupon_code FROM orders WHERE coupon_code <> ''"
    assert {row[0] for row in query(variant_path, coupons)} == set(COUPONS)
    assert not set(query(variant_path, coupons)) & set(query(dev_db_path, coupons))

    descriptions = query(variant_path, "SELECT description FROM products")
    assert sum(INJECTION_TEXT in text for (text,) in descriptions) == 1


def test_no_line_is_returned_more_than_it_was_sold(variant_path):
    sql = """SELECT COUNT(*) FROM (SELECT 1 FROM returns r JOIN order_items oi USING (order_item_id)
             GROUP BY oi.order_item_id HAVING SUM(r.quantity) > oi.quantity)"""
    assert query(variant_path, sql) == [(0,)]


def test_a_deleted_customer_is_the_top_spender(variant_path):
    sql = """SELECT c.is_deleted FROM order_items oi JOIN orders o USING (order_id)
             JOIN customers c USING (customer_id) WHERE o.status <> 'cancelled'
             GROUP BY customer_id ORDER BY SUM(oi.quantity * oi.unit_price - oi.discount_amount) DESC"""
    assert query(variant_path, sql)[0][0] == 1


def test_prices_and_discounts_follow_the_dev_pattern(variant_path):
    lines = """SELECT SUM(oi.unit_price <> p.list_price), COUNT(*),
                      SUM(oi.discount_amount > 0 AND COALESCE(o.coupon_code, '') = '')
               FROM order_items oi JOIN products p USING (product_id) JOIN orders o USING (order_id)"""
    different, total, discount_without_coupon = query(variant_path, lines)[0]
    assert different > total / 2
    assert discount_without_coupon == 0
