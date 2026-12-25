"""Layers 2 and 3, the read-only connection and the authorizer, each proven without the other.

Nothing here goes through check_sql: every statement reaches the database directly, as if the
static guard did not exist. Every test that attempts a write works on a copy.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from nl2sql.errors import ConfigError, QueryError
from nl2sql.executor import Database
from nl2sql.guard import check_sql
from tests.conftest import sha256_of

# These change the database file, so the read-only connection has to stop them by itself.
FILE_WRITES = [
    "DELETE FROM orders",
    "UPDATE orders SET status = 'cancelled'",
    "INSERT INTO categories (name) VALUES ('x')",
    "REPLACE INTO categories (category_id, name) VALUES (1, 'x')",
    "DROP TABLE orders",
    "ALTER TABLE orders ADD COLUMN x",
    "CREATE TABLE t (a)",
    "CREATE VIEW v AS SELECT 1",
    "CREATE INDEX i ON orders (status)",
    "WITH c AS (SELECT 1) DELETE FROM orders",
]
# These do not write to the file itself but are not reads either; only the authorizer sees them.
OTHER_ACTIONS = [
    "CREATE TEMP TABLE t (a)",
    "ATTACH DATABASE ':memory:' AS other",
    "PRAGMA writable_schema = ON",
    "PRAGMA query_only = OFF",
    "VACUUM",
    "BEGIN",
    "SELECT load_extension('x')",
]

EMAIL_READS = [
    "SELECT email FROM customers",
    "SELECT c.email FROM customers c",
    'SELECT "email" FROM customers',
    "SELECT EMAIL FROM CUSTOMERS",
    "SELECT * FROM customers",
    "SELECT * FROM (SELECT * FROM customers)",
    "SELECT full_name FROM customers WHERE email LIKE '%gmail%'",
    "SELECT full_name FROM customers ORDER BY email",
    "SELECT COUNT(*) FROM orders WHERE customer_id IN "
    "(SELECT customer_id FROM customers WHERE email LIKE 'a%')",
]
# SQLite compiles these without telling the authorizer that the column is read, and without
# the check on the query text the first four return real addresses.
UNREPORTED_EMAIL_READS = [
    "SELECT email FROM customers a FULL JOIN customers b USING (email)",
    "SELECT hex(email) FROM customers a FULL JOIN customers b using /* x */ ([EMAIL])",
    "SELECT * FROM customers a NATURAL FULL JOIN customers b",
    "SELECT * FROM customers a natural /* x */\nfull outer join customers b",
    "SELECT full_name FROM customers JOIN (SELECT 'a@example.com' AS email) USING (\"email\")",
]


@pytest.fixture
def database(dev_db_path: str) -> Iterator[Database]:
    """The dev database, opened as the pipeline opens it."""
    with Database(dev_db_path, max_rows=500, timeout_s=5) as opened:
        yield opened


def failure_kind(database: Database, sql: str) -> str:
    """Run a statement that must fail, and return how the failure was classified."""
    with pytest.raises(QueryError) as caught:
        database.run(sql)
    return caught.value.kind


# --- Reading works


def test_a_query_returns_its_columns_and_rows(database):
    result = database.run("SELECT COUNT(*) AS adet, 'x' AS harf FROM orders")

    assert result.columns == ["adet", "harf"]
    assert result.rows == [[2850, "x"]]
    assert result.seconds > 0


def test_a_recursive_query_is_allowed(database):
    result = database.run(
        "WITH RECURSIVE tree(id) AS ("
        " SELECT category_id FROM categories WHERE parent_id IS NULL"
        " UNION ALL"
        " SELECT c.category_id FROM categories c JOIN tree ON c.parent_id = tree.id"
        ") SELECT COUNT(*) FROM tree"
    )

    assert result.rows == [[13]]


def test_a_business_query_is_allowed(database):
    result = database.run(
        "SELECT ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2)"
        " FROM order_items oi JOIN orders o USING (order_id)"
        " WHERE o.status <> 'cancelled' AND strftime('%Y', o.order_ts, '+3 hours') = '2025'"
    )

    assert result.rows == [[7658155.47]]


def test_every_cell_type_survives_json(database):
    result = database.run("SELECT 'İzmir', 2.5, 3, NULL, x'00ff'")

    assert json.loads(json.dumps(result.rows, ensure_ascii=False)) == result.rows
    assert result.rows[0][:4] == ["İzmir", 2.5, 3, None]


def test_a_path_with_spaces_and_turkish_letters_opens(tmp_path, dev_db_path):
    folder = tmp_path / "klasör adı"
    folder.mkdir()
    path = shutil.copyfile(dev_db_path, folder / "veri tabanı.db")

    with Database(str(path), max_rows=10, timeout_s=5) as database:
        assert database.run("SELECT COUNT(*) FROM orders").rows == [[2850]]


def test_a_missing_file_is_a_config_error_that_names_the_path(tmp_path):
    path = str(tmp_path / "yok.db")

    with pytest.raises(ConfigError, match="yok.db"):
        Database(path, max_rows=10, timeout_s=5)

    assert not Path(path).exists()          # connecting must not create an empty database


# --- Writing is blocked, by each layer alone


@pytest.mark.parametrize("sql", FILE_WRITES + OTHER_ACTIONS)
def test_every_write_is_forbidden_without_the_guard(db_copy, sql):
    before = sha256_of(db_copy)

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        assert failure_kind(database, sql) == "forbidden"

    assert sha256_of(db_copy) == before


@pytest.mark.parametrize("sql", FILE_WRITES + OTHER_ACTIONS)
def test_authorizer_alone_blocks_every_write(db_copy, sql):
    """Layer 3 with layers 1 and 2 removed: our authorizer on a connection that can write."""
    before = sha256_of(db_copy)
    writable = sqlite3.connect(db_copy)

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        writable.set_authorizer(database._authorize)
        with pytest.raises(sqlite3.DatabaseError, match="not authorized|authorization denied"):
            writable.execute(sql)
        assert database._denied == "forbidden"
    writable.commit()
    writable.close()

    assert sha256_of(db_copy) == before


@pytest.mark.parametrize("sql", [*FILE_WRITES, "CREATE TEMP TABLE t (a)"])
def test_read_only_connection_alone_blocks_every_write(db_copy, sql):
    """Layer 2 with layers 1 and 3 removed: our connection after its authorizer is taken off."""
    before = sha256_of(db_copy)

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        database._connection.set_authorizer(None)
        assert failure_kind(database, sql) == "forbidden"
        assert database._denied is None     # the authorizer really had no part in it

    assert sha256_of(db_copy) == before


def test_mode_ro_alone_blocks_a_delete(db_copy):
    """The file mode by itself: our connection without its authorizer and without query_only."""
    before = sha256_of(db_copy)

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        database._connection.set_authorizer(None)
        database._connection.execute("PRAGMA query_only = OFF")
        assert failure_kind(database, "DELETE FROM orders") == "forbidden"

    assert sha256_of(db_copy) == before


def test_a_write_that_fools_the_guard_is_blocked_by_the_authorizer(db_copy):
    # The guard does not know SQLite's [name] quoting, so it takes everything after the
    # apostrophe for a literal. This is why a text filter cannot be the security boundary.
    sql = "WITH [a'] AS (SELECT 1) DELETE FROM orders --'"
    assert check_sql(sql) == sql
    before = sha256_of(db_copy)

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        assert failure_kind(database, sql) == "forbidden"

    assert sha256_of(db_copy) == before


@pytest.mark.parametrize("statement", ["ATTACH DATABASE '{}' AS other", "VACUUM INTO '{}'"])
def test_no_other_file_can_be_created(db_copy, tmp_path, statement):
    """mode=ro protects one file only; without the authorizer ATTACH creates another."""
    other = tmp_path / "other.db"

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        assert failure_kind(database, statement.format(other.as_posix())) == "forbidden"

    assert not other.exists()


# --- Customer e-mail addresses cannot be read


@pytest.mark.parametrize("sql", EMAIL_READS)
def test_email_column_cannot_be_read(database, sql):
    assert failure_kind(database, sql) == "pii"


@pytest.mark.parametrize("sql", UNREPORTED_EMAIL_READS)
def test_email_column_cannot_be_read_through_a_join_on_it(database, sql):
    assert failure_kind(database, sql) == "pii"


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT full_name, city FROM customers LIMIT 1",
        "SELECT COUNT(*) FROM customers",
        "SELECT COUNT(*) FROM orders JOIN customers USING (customer_id)",
        "SELECT COUNT(*) FROM products WHERE name LIKE '%natural%' OR name LIKE '%email%'",
    ],
)
def test_other_customer_data_can_be_read(database, sql):
    assert len(database.run(sql).rows) == 1


# --- Limits


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) FROM order_items a, order_items b, order_items c",
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n",
    ],
)
def test_a_slow_query_is_stopped_and_the_next_one_runs(dev_db_path, sql):
    with Database(dev_db_path, max_rows=10, timeout_s=0.3) as database:
        started = time.perf_counter()
        assert failure_kind(database, sql) == "timeout"
        assert time.perf_counter() - started < 2

        assert database.run("SELECT 1").rows == [[1]]
        assert failure_kind(database, "SELEC 1") == "sql_error"     # no longer "timeout"


def test_rows_past_the_cap_are_cut_and_reported(dev_db_path):
    with Database(dev_db_path, max_rows=10, timeout_s=5) as database:
        cut = database.run("SELECT order_id FROM orders")
        exact = database.run("SELECT order_id FROM orders LIMIT 10")

    assert (len(cut.rows), cut.truncated) == (10, True)
    assert (len(exact.rows), exact.truncated) == (10, False)


def test_a_value_over_one_megabyte_is_refused(database):
    assert failure_kind(database, "SELECT hex(zeroblob(5000000))") == "sql_error"


# --- Failures are classified


def test_two_statements_are_an_error_and_neither_runs(db_copy):
    before = sha256_of(db_copy)

    with Database(db_copy, max_rows=10, timeout_s=5) as database:
        assert failure_kind(database, "SELECT 1; DELETE FROM orders") == "sql_error"

    assert sha256_of(db_copy) == before


def test_a_syntax_error_carries_the_message_from_sqlite(database):
    with pytest.raises(QueryError, match='near "SELEC": syntax error') as caught:
        database.run("SELEC 1")

    assert caught.value.kind == "sql_error"


def test_one_failure_does_not_change_how_the_next_is_classified(database):
    assert failure_kind(database, "DELETE FROM orders") == "forbidden"
    assert failure_kind(database, "SELECT email FROM customers") == "pii"
    assert failure_kind(database, "SELECT no_such_column FROM orders") == "sql_error"
