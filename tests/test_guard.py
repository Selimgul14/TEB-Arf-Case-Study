"""Layer 1, the static guard: what it accepts, what it rejects, and the reason it gives."""

from __future__ import annotations

import pytest

from nl2sql.errors import GuardError
from nl2sql.guard import check_sql
from nl2sql.turkish import city_norm_sql


def reason_for(sql: str | None) -> str:
    """The reason the guard gives for rejecting a statement."""
    with pytest.raises(GuardError) as caught:
        check_sql(sql)
    return caught.value.reason


@pytest.mark.parametrize(
    ("sql", "cleaned"),
    [
        ("SELECT 1", "SELECT 1"),
        ("select 1", "select 1"),
        ("  SELECT 1 ;  ", "SELECT 1"),
        ("SELECT 1;;\n", "SELECT 1"),
        ("WITH t AS (SELECT 1) SELECT * FROM t", "WITH t AS (SELECT 1) SELECT * FROM t"),
        ("/* note */ SELECT 1", "/* note */ SELECT 1"),
        ("-- note\nSELECT 1", "-- note\nSELECT 1"),
    ],
)
def test_a_single_read_statement_is_returned_cleaned(sql, cleaned):
    assert check_sql(sql) == cleaned


@pytest.mark.parametrize(
    "sql",
    ["```sql\nSELECT 1;\n```", "```\nSELECT 1\n```", "\n```SQL\nSELECT 1\n```\n"],
)
def test_a_markdown_code_fence_is_removed(sql):
    assert check_sql(sql) == "SELECT 1"


@pytest.mark.parametrize("sql", ["", "   ", None, ";", "-- only a comment", "/* never closed"])
def test_a_statement_with_no_code_is_empty(sql):
    assert reason_for(sql) == "empty"


@pytest.mark.parametrize("sql", ["SELECT 1; DROP TABLE orders", "SELECT 1; SELECT 2"])
def test_a_second_statement_is_rejected(sql):
    assert reason_for(sql) == "multiple_statements"


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO categories (name) VALUES ('x')",
        "UPDATE orders SET status = 'cancelled'",
        "DELETE FROM orders",
        "DROP TABLE orders",
        "ALTER TABLE orders ADD COLUMN x",
        "CREATE TABLE t (a)",
        "TRUNCATE TABLE orders",
        "ATTACH DATABASE 'other.db' AS other",
        "DETACH DATABASE other",
        "PRAGMA query_only = OFF",
        "VACUUM",
        "REINDEX",
        "REPLACE INTO categories (category_id, name) VALUES (1, 'x')",
        "replace /* hidden */ into categories (name) values ('x')",
        "delete from orders",
    ],
)
def test_a_write_statement_is_rejected_as_a_write(sql):
    assert reason_for(sql) == "write"


@pytest.mark.parametrize(
    "sql",
    [
        "WITH c AS (SELECT 1) DELETE FROM orders",
        "/* SELECT */ DELETE FROM orders",
        "SELECT 'it''s' FROM t UNION DELETE FROM orders",
        "EXPLAIN DELETE FROM orders",
    ],
)
def test_a_write_keyword_later_in_the_statement_is_found(sql):
    assert reason_for(sql) == "write"


@pytest.mark.parametrize("sql", ["EXPLAIN SELECT 1", "VALUES (1)", "BEGIN", "Üzgünüm, yapamam."])
def test_anything_that_is_not_a_select_is_rejected(sql):
    assert reason_for(sql) == "not_select"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM returns WHERE reason = 'delete; drop table'",
        "SELECT 'it''s; fine'",
        'SELECT 1 AS "drop; table"',
        "SELECT 1 -- then delete; it",
        "SELECT /* update; */ 1",
    ],
)
def test_keywords_inside_literals_names_and_comments_are_ignored(sql):
    assert check_sql(sql) == sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT replace(lower(city), 'ı', 'i') FROM customers",
        f"SELECT COUNT(*) FROM customers c WHERE {city_norm_sql('c.city')} = 'istanbul'",
        "SELECT created_at, updated, last_update FROM t",
    ],
)
def test_lookalikes_of_write_keywords_are_accepted(sql):
    assert check_sql(sql) == sql
