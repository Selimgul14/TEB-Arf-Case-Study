"""Describe the database to the model: schema and value hints, read at run time.

Every concrete value in the text (category, status, coupon, city, date) is read from the
database at `path`. The notes in this file hold meaning only, so the same code describes a
database it has never seen.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from nl2sql.turkish import fold_tr

# A column with more distinct values than this is free text, not a list worth showing.
MAX_LISTED_VALUES = 40

# Meaning the column name does not carry. A column without an entry is still listed.
_COLUMN_NOTES: dict[tuple[str, str], str] = {
    ("categories", "parent_id"): "NULL for a top-level category",
    ("customers", "full_name"): "may be shown; not unique, so identify customers by customer_id",
    ("customers", "city"): "typed by hand, may be NULL; see City spellings",
    ("customers", "signup_date"): "'YYYY-MM-DD', already a Türkiye calendar date",
    ("customers", "is_deleted"):
        "1 = deleted their account: not counted as a customer, but their orders count in revenue",
    ("products", "category_id"): "the product's own category, at any level of the tree",
    ("products", "list_price"): "today's catalogue price in TL; never used for revenue",
    ("products", "is_active"): "1 = on sale, 0 = no longer on sale",
    ("products", "description"): "free text",
    ("orders", "order_ts"):
        "'YYYY-MM-DD HH:MM:SS' in UTC; shift by '+3 hours' before filtering or grouping",
    ("orders", "status"):
        "pending = beklemede, shipped = kargoda, delivered = teslim edildi, cancelled = iptal "
        "edildi; revenue counts every status except 'cancelled'",
    ("orders", "coupon_code"): "NULL or '' when no coupon was used",
    ("orders", "shipping_fee"): "TL, once per order; not revenue",
    ("order_items", "quantity"): "units sold",
    ("order_items", "unit_price"): "TL per unit at the time of sale; the price to use for revenue",
    ("order_items", "discount_amount"):
        "TL discount for the whole line; do not multiply by quantity",
    ("returns", "order_item_id"): "one order line can have several return rows",
    ("returns", "return_date"): "'YYYY-MM-DD', already a Türkiye calendar date",
    ("returns", "quantity"): "units returned; can be fewer than were sold",
    ("returns", "refund_amount"): "TL refunded by this return",
}

# Not listed as columns, so the model is never offered something the engine will refuse. The
# sentence tells it that the data exists, which it needs in order to explain a refusal.
_PROTECTED_COLUMNS: dict[tuple[str, str], str] = {
    ("customers", "email"):
        "The table also has an e-mail column. It is personal data: the database refuses every "
        "query that reads it.",
}

# TEXT columns whose values are not listed on the column line.
_NO_VALUE_LIST = {
    # Names of people and free text: personal data, or too long to be useful.
    ("customers", "full_name"),
    ("products", "name"),
    ("products", "description"),
    # Dates: the Dates section gives their range.
    ("customers", "signup_date"),
    ("orders", "order_ts"),
    ("returns", "return_date"),
    # Shown once, in the section made for them.
    ("categories", "name"),
    ("customers", "city"),
}


def describe_database(path: str) -> str:
    """Return the prompt-ready description of the database at `path`."""
    # A plain read-only connection. executor.Database cannot be used: its authorizer denies
    # PRAGMA. The queries here are fixed and contain no user input, so they need no authorizer.
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        return "\n\n".join([
            _tables(connection),
            _category_tree(connection),
            _city_spellings(connection),
            _dates(connection),
        ])


def _tables(connection: sqlite3.Connection) -> str:
    names = [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    header = (
        "## Tables\n"
        "\"->\" marks a foreign key. \"Values\" lists everything the column contains, most frequent "
        "first, as SQL literals. Amounts are Turkish lira (TL)."
    )
    return "\n\n".join([header] + [_table(connection, name) for name in names])


def _table(connection: sqlite3.Connection, table: str) -> str:
    row_count = connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
    # foreign_key_list columns: id, seq, table, from, to, ...
    targets = {
        row[3]: f"{row[2]}.{row[4]}"
        for row in connection.execute(f'PRAGMA foreign_key_list("{table}")')
    }
    lines = [f"{table} ({row_count} rows)"]
    # table_info columns: cid, name, type, notnull, default, pk
    for _, column, sql_type, _, _, is_key in connection.execute(f'PRAGMA table_info("{table}")'):
        if (table, column) in _PROTECTED_COLUMNS:
            continue
        line = f"  {column} {sql_type}"
        if is_key:
            line += " primary key"
        if column in targets:
            line += f" -> {targets[column]}"
        if (table, column) in _COLUMN_NOTES:
            line += f": {_COLUMN_NOTES[table, column]}"
        if sql_type == "TEXT" and (table, column) not in _NO_VALUE_LIST:
            line += _value_list(connection, table, column)
        lines.append(line)
    lines += [f"  {text}" for (owner, _), text in _PROTECTED_COLUMNS.items() if owner == table]
    return "\n".join(lines)


def _value_list(connection: sqlite3.Connection, table: str, column: str) -> str:
    values = _values_by_frequency(connection, table, column)
    if len(values) > MAX_LISTED_VALUES:
        return ""
    return ". Values: " + ", ".join(_literal(value) for value in values)


def _values_by_frequency(
    connection: sqlite3.Connection, table: str, column: str
) -> list[str | None]:
    rows = connection.execute(
        f'SELECT "{column}" FROM "{table}" GROUP BY "{column}" ORDER BY COUNT(*) DESC, "{column}"'
    )
    return [row[0] for row in rows]


def _literal(value: str | None) -> str:
    """Write a value as a SQL literal, which makes a leading or trailing space visible."""
    return "NULL" if value is None else "'" + value.replace("'", "''") + "'"


def _category_tree(connection: sqlite3.Connection) -> str:
    children: dict[int | None, list[tuple[int, str, int]]] = {}
    for category_id, name, parent_id, product_count in connection.execute(
        "SELECT c.category_id, c.name, c.parent_id,"
        " (SELECT COUNT(*) FROM products p WHERE p.category_id = c.category_id)"
        " FROM categories c ORDER BY c.category_id"
    ):
        children.setdefault(parent_id, []).append((category_id, name, product_count))

    lines = [
        "## Category tree",
        "Subcategories are indented under their parent. The product count covers products attached "
        "directly to that category, not to its subcategories.",
    ]

    def add_level(parent_id: int | None, depth: int) -> None:
        for category_id, name, product_count in children.get(parent_id, []):
            indent = "  " * depth
            lines.append(f"{indent}{_literal(name)} (id {category_id}, {product_count} products)")
            add_level(category_id, depth + 1)

    add_level(None, 1)
    return "\n".join(lines)


def _city_spellings(connection: sqlite3.Connection) -> str:
    groups: dict[str | None, list[str]] = {}
    for raw in _values_by_frequency(connection, "customers", "city"):
        # `or None` puts an empty city with the missing ones: neither names a city.
        groups.setdefault(fold_tr(raw) or None, []).append(_literal(raw))

    lines = [
        "## City spellings",
        "Each line is one real city: the key to compare with, then every spelling stored in "
        "customers.city.",
    ]
    missing = groups.pop(None, None)
    lines += [f"  {key}: {', '.join(spellings)}" for key, spellings in groups.items()]
    if missing:
        lines.append(f"  (city unknown): {', '.join(missing)}")
    return "\n".join(lines)


def _dates(connection: sqlite3.Connection) -> str:
    first, last, today, this_month, last_month = connection.execute(
        "SELECT MIN(ts), MAX(ts), date(MAX(ts)), strftime('%Y-%m', MAX(ts)),"
        " strftime('%Y-%m', MAX(ts), 'start of month', '-1 month')"
        " FROM (SELECT datetime(order_ts, '+3 hours') AS ts FROM orders)"
    ).fetchone()
    if today is None:
        return "## Dates\nThere are no orders in the database."

    years = connection.execute(
        "SELECT strftime('%Y', order_ts, '+3 hours') AS year, COUNT(*) FROM orders"
        " GROUP BY year ORDER BY year"
    ).fetchall()
    # Not simply the latest year: an order placed after 21:00 UTC on 31 December belongs to the
    # next year in Türkiye, and one such order must not move "Mart ayı" to an empty year.
    main_year = max(years, key=lambda row: row[1])[0]
    signups = connection.execute("SELECT MIN(signup_date), MAX(signup_date) FROM customers")
    returns = connection.execute("SELECT MIN(return_date), MAX(return_date) FROM returns")
    return "\n".join([
        "## Dates",
        f"Orders run from {first} to {last} in Türkiye time. Orders per year: "
        + ", ".join(f"{year}: {count}" for year, count in years) + ".",
        f"The data stops there, so \"today\" is {today}, the date of the latest order: \"bu ay\" "
        f"is {this_month} and \"geçen ay\" is {last_month}.",
        f"A month or quarter named without a year is in {main_year}, the year with the most "
        "orders.",
        "signup_date runs from {} to {}.".format(*signups.fetchone()),
        "return_date runs from {} to {}.".format(*returns.fetchone()),
    ])
