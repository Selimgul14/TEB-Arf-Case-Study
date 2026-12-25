"""The schema text shows the model what is really in the database, and nothing personal."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from nl2sql.schema import MAX_LISTED_VALUES, describe_database
from tests.conftest import sha256_of


@pytest.fixture
def dev_text(dev_db_path: str) -> str:
    return describe_database(dev_db_path)


@pytest.fixture
def small_db(tmp_path: Path, dev_db_path: str) -> str:
    """An empty database with the dev schema. The tests put in what they need."""
    path = str(tmp_path / "small.db")
    with closing(sqlite3.connect(Path(dev_db_path).as_uri() + "?mode=ro", uri=True)) as source:
        statements = [row[0] for row in source.execute("SELECT sql FROM sqlite_master")]
    with closing(sqlite3.connect(path)) as target:
        for statement in statements:
            target.execute(statement)
        target.commit()
    return path


def insert(path: str, table: str, rows: list[tuple]) -> None:
    marks = ", ".join("?" * len(rows[0]))
    with closing(sqlite3.connect(path)) as connection:
        connection.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
        connection.commit()


def section(text: str, title: str) -> list[str]:
    """The lines of one '## title' section, without its heading."""
    return text.split(f"## {title}\n")[1].split("\n\n")[0].splitlines()


# --- the dev database ---


def test_dev_text_shows_the_tables_and_the_values_in_them(dev_text):
    for table in ("categories", "customers", "products", "orders", "order_items", "returns"):
        assert f"\n{table} (" in dev_text
    for value in ("Elektronik", "cancelled", "HOSGELDIN10", "' İstanbul'", "2025-12-31"):
        assert value in dev_text


def test_columns_carry_their_key_and_their_foreign_key(dev_text):
    assert "  order_id INTEGER primary key" in dev_text
    assert "  customer_id INTEGER -> customers.customer_id" in dev_text


def test_no_personal_data_in_the_text(dev_text, dev_db_path):
    with closing(sqlite3.connect(Path(dev_db_path).as_uri() + "?mode=ro", uri=True)) as db:
        names = [row[0] for row in db.execute("SELECT full_name FROM customers LIMIT 20")]
    assert "@" not in dev_text
    assert not [name for name in names if name in dev_text]


def test_email_is_announced_but_not_offered_as_a_column(dev_text):
    assert not [line for line in dev_text.splitlines() if line.strip().startswith("email")]
    assert "e-mail column" in dev_text


def test_text_stays_small(dev_text):
    assert len(dev_text) < 6000


def test_twelve_cities_and_one_line_for_the_unknown(dev_text):
    header, *lines = section(dev_text, "City spellings")
    assert len(lines) == 13
    assert "  istanbul: 'İstanbul', 'Istanbul', 'istanbul', 'ISTANBUL', ' İstanbul'" in lines
    assert lines[-1] == "  (city unknown): NULL"


def test_relative_dates_are_anchored_to_the_latest_order(dev_text):
    dates = "\n".join(section(dev_text, "Dates"))
    assert '"today" is 2025-12-31' in dates
    assert '"bu ay" is 2025-12 and "geçen ay" is 2025-11' in dates


def test_reading_the_schema_leaves_the_file_unchanged(db_copy):
    before = sha256_of(db_copy)
    describe_database(db_copy)
    assert sha256_of(db_copy) == before


def test_missing_file_is_an_error_and_is_not_created(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(sqlite3.OperationalError):
        describe_database(str(path))
    assert not path.exists()


# --- a database the code has never seen ---


def test_other_values_are_read_from_the_database(small_db):
    insert(small_db, "categories", [(1, "Spor", None), (2, "Outdoor", 1), (3, "Çadır", 2)])
    insert(small_db, "products", [(1, "Kamp Çadırı", 3, 900.0, 1, None)])
    insert(small_db, "customers", [
        (1, "Test Bir", "t1@example.com", "IZMIR", "2024-05-01", 0),
        (2, "Test İki", "t2@example.com", "İzmir ", "2024-05-02", 0),
        (3, "Test Üç", "t3@example.com", "izmir", "2024-05-03", 0),
        (4, "Test Dört", "t4@example.com", "", "2024-05-04", 0),
        (5, "Test Beş", "t5@example.com", None, "2024-05-05", 0),
    ])
    insert(small_db, "orders", [(1, 1, "2024-06-01 10:00:00", "returned", "YAZ30", 0.0)])
    text = describe_database(small_db)

    assert section(text, "Category tree")[1:] == [
        "  'Spor' (id 1, 0 products)",
        "    'Outdoor' (id 2, 0 products)",
        "      'Çadır' (id 3, 1 products)",
    ]
    assert "Values: 'returned'" in text
    assert "Values: 'YAZ30'" in text
    assert section(text, "City spellings")[1:] == [
        "  izmir: 'IZMIR', 'izmir', 'İzmir '",
        "  (city unknown): NULL, ''",
    ]
    assert "2025" not in text


def test_one_late_order_does_not_move_the_default_year(small_db):
    """21:30 UTC on 31 December is already the next year in Türkiye."""
    insert(small_db, "orders", [
        (1, 1, "2025-03-10 10:00:00", "delivered", None, 0.0),
        (2, 1, "2025-04-10 10:00:00", "delivered", None, 0.0),
        (3, 1, "2025-12-31 21:30:00", "delivered", None, 0.0),
    ])
    dates = "\n".join(section(describe_database(small_db), "Dates"))
    assert "2025: 2, 2026: 1" in dates
    assert '"today" is 2026-01-01' in dates
    assert '"geçen ay" is 2025-12' in dates
    assert "without a year is in 2025" in dates


def test_a_column_with_many_values_is_not_listed(small_db):
    insert(small_db, "orders", [
        (n, 1, "2025-03-10 10:00:00", "delivered", f"KUPON{n}", 0.0)
        for n in range(MAX_LISTED_VALUES + 1)
    ])
    assert "KUPON" not in describe_database(small_db)


def test_an_unexpected_column_is_listed_without_a_note(small_db):
    with closing(sqlite3.connect(small_db)) as connection:
        connection.execute("ALTER TABLE products ADD COLUMN brand_id INTEGER")
    assert "\n  brand_id INTEGER\n" in describe_database(small_db)


def test_a_quote_in_a_value_is_escaped_as_in_sql(small_db):
    insert(small_db, "categories", [(1, "Levi's", None)])
    assert "'Levi''s'" in describe_database(small_db)


def test_a_database_without_orders_is_still_described(small_db):
    assert "There are no orders" in describe_database(small_db)
