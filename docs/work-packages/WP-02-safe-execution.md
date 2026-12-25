# WP-02: Safe execution layer

**Status:** done
**Depends on:** WP-01
**Wave:** 2 (parallel with WP-03, WP-04, WP-07, WP-09)
**Estimated effort:** 60–75 minutes
**Grading weight this serves:** safety and behaviour (20%), plus the "tests for the safety layer" bonus

## Goal

Make it technically impossible for any SQL string, whoever wrote it, to change the database or read a customer e-mail address, and bound how long a query runs and how many rows it returns. After this work package Selim can say in the interview: "even if the model emits `DROP TABLE`, three independent layers stop it, and here is the test for each."

## Files you own

| File | Purpose |
|---|---|
| `nl2sql/guard.py` | Static check of a SQL string before it reaches the database |
| `nl2sql/executor.py` | The `Database` class: read-only connection, authorizer, timeout, row cap |
| `nl2sql/pii.py` | E-mail scrubbing of text and rows |
| `tests/test_guard.py`, `tests/test_executor.py`, `tests/test_pii.py` | Proof |

## Background: what was verified on this machine

These behaviours were tested on 2026-12-25 against `ecommerce_dev.db` with Python 3.13.5 and SQLite 3.49.1. Build on them; re-test anything you rely on beyond them.

| Fact | Consequence |
|---|---|
| A connection opened with `file:...?mode=ro` rejects `DELETE`, `UPDATE`, `INSERT`, `REPLACE INTO`, `DROP`, `CREATE TABLE/VIEW/INDEX` with `OperationalError: attempt to write a readonly database` | Layer 2 works with no help from the other layers |
| On that same connection `CREATE TEMP TABLE` and `ATTACH DATABASE` **succeed**, and `PRAGMA query_only = OFF` is accepted | `mode=ro` alone is incomplete: `ATTACH` could create and write another file. Layer 3 is required |
| `PRAGMA query_only = ON` additionally blocks `CREATE TEMP TABLE` | Set it, before installing the authorizer |
| An authorizer returning `SQLITE_DENY` for every action except `SQLITE_SELECT`, `SQLITE_READ`, `SQLITE_FUNCTION`, `SQLITE_RECURSIVE` blocks `DELETE`, `UPDATE`, `INSERT`, `DROP`, `CREATE TEMP TABLE`, `PRAGMA`, `ATTACH`, `BEGIN`, `VACUUM`, and `WITH ... DELETE`, each with `DatabaseError: not authorized` (or `authorization denied`) | The engine's own parser decides, at prepare time, before anything runs |
| The same authorizer still allows plain `SELECT`, joins, `WITH RECURSIVE`, `strftime`, `round`, `count`, and `SELECT ... FROM sqlite_master` | Legitimate analytics are unaffected |
| Denying `SQLITE_READ` on `("customers", "email")` blocks `SELECT email`, `SELECT c.email`, `SELECT "email"`, `SELECT EMAIL FROM CUSTOMERS`, `SELECT *`, `SELECT * FROM (SELECT * FROM customers)`, `WHERE email LIKE ...`, `ORDER BY email`, and a subquery that filters on it, with `DatabaseError: access to customers.email is prohibited` | The e-mail rule is enforced by the engine. `SELECT count(*) FROM customers` and `JOIN customers USING (customer_id)` still work |
| The authorizer also denies `PRAGMA table_info(...)` and `pragma_table_info(...)` | Schema introspection (WP-04) uses its own plain read-only connection, never this one |
| `set_progress_handler(fn, 10000)` with `fn` returning 1 after a deadline stops a three-way cross join and an infinite recursive CTE after the deadline, raising `OperationalError: interrupted`; the connection is usable afterwards | Timeout without threads |
| `cursor.fetchmany(n + 1)` returns at most `n + 1` rows | Row cap without rewriting the SQL |
| `connection.execute("SELECT 1; SELECT 2")` raises `ProgrammingError: You can only execute one statement at a time.` (a `sqlite3.Warning` before Python 3.12) | Catch `(sqlite3.Error, sqlite3.Warning)` |
| `connection.execute("")` and a comment-only string return no rows and no error | The guard must reject empty input itself |
| `Path(p).resolve().as_uri() + "?mode=ro"` opens a database whose path contains spaces and Turkish letters | Build the URI this way |
| `connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)` makes `hex(zeroblob(5000000))` fail with `DataError: string or blob too big` while normal queries run (Python 3.11+) | Cheap memory guard |

## The three layers

Each layer must hold with the other two removed. That independence is the claim the tests prove.

| Layer | Where | What it stops | What it cannot do alone |
|---|---|---|---|
| 1. Static guard | `guard.check_sql` | Empty input, anything that is not a single `SELECT`/`WITH` statement, write keywords. Gives a precise reason so the pipeline can answer "I can only read" without touching the database | It is text matching; treat it as a courtesy filter, never as the boundary |
| 2. Read-only connection | `mode=ro` + `PRAGMA query_only = ON` | Any write to the database file, at the operating-system level | Temp tables, `ATTACH` |
| 3. Authorizer | `connection.set_authorizer` | Every action that is not a read, and every read of `customers.email`, decided by SQLite's own parser | Nothing known; this is the real boundary |

The reason layer 3 is the boundary: a text filter and the database can disagree about what a string means (comments, quoting, odd syntax). The authorizer is called by the same parser that will execute the statement, so there is nothing to disagree about.

## Specification

### `nl2sql/guard.py`

```python
def check_sql(sql: str | None) -> str:
    """Return the cleaned statement ready to execute, or raise GuardError."""
```

Steps, in order:

1. `None`, empty, or whitespace-only input raises `GuardError("empty")`.
2. **Clean:** strip surrounding whitespace, then strip trailing semicolons and whitespace. A model that wraps its SQL in a Markdown code fence is common: remove a leading ```` ```sql ```` or ```` ``` ```` line and a trailing ```` ``` ```` line first. The cleaned string is what gets returned and executed.
3. **Build the analysis text** with a small character scanner that walks the cleaned string once and replaces with spaces: the contents of single-quoted string literals (`''` is an escaped quote), the contents of double-quoted identifiers, `-- line comments`, and `/* block comments */`. An unterminated literal or comment runs to the end of the string. The analysis text is used for the checks below only; a keyword inside a literal such as `WHERE reason = 'delete; drop'` must not trip them.
4. If the analysis text is blank (the statement was only comments), raise `GuardError("empty")`.
5. If the analysis text contains `;`, raise `GuardError("multiple_statements")`.
6. Take the first word of the analysis text, upper-cased. If it is `SELECT` or `WITH`, continue. If it is a write keyword (list below), raise `GuardError("write")`. Otherwise raise `GuardError("not_select")`; this covers `EXPLAIN`, `PRAGMA` and anything unexpected.
7. Search the whole analysis text for write keywords as whole words, case-insensitively. Any hit raises `GuardError("write")`. This catches `WITH c AS (...) DELETE FROM ...`.

Write keywords: `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `ATTACH`, `DETACH`, `PRAGMA`, `VACUUM`, `REINDEX`, and the two-word form `REPLACE INTO`.

`REPLACE` on its own stays legal: the city normalisation in `docs/data-notes.md` is twelve nested `replace(...)` calls. Match `REPLACE` only when followed by whitespace and `INTO`.

Use `re` with `\b` word boundaries so that a column named `updated_at` or `created` passes.

Keep the scanner readable: a loop with an explicit `state` variable (`"code"`, `"string"`, `"identifier"`, `"line_comment"`, `"block_comment"`) is easier to explain than a regular expression that tries to do all of it.

### `nl2sql/executor.py`

```python
class Database:
    """A SQLite database that can only be read, and only within limits."""

    def __init__(self, path: str, *, max_rows: int, timeout_s: float) -> None: ...
    def run(self, sql: str) -> QueryResult: ...
    def close(self) -> None: ...
    def __enter__(self) -> "Database": ...
    def __exit__(self, *exc) -> None: ...
```

**`__init__`**

1. If `path` is not an existing file, raise `ConfigError` with a Turkish message naming the path (`messages.DB_NOT_FOUND`). Checking first gives a clear error; SQLite's own is `unable to open database file`.
2. Connect with `sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)`.
3. Execute `PRAGMA query_only = ON`. This must come before step 5, because the authorizer denies `PRAGMA`.
4. When `hasattr(connection, "setlimit")`, call `connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)`. Comment why: one cell can never need more than 1 MB here, and the limit stops a query from building a gigabyte string.
5. Install the authorizer and the progress handler (`set_progress_handler(self._deadline_passed, 10_000)`).

**The authorizer**

```python
_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
                    sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
_PROTECTED_COLUMNS = {("customers", "email")}
_BLOCKED_FUNCTIONS = {"load_extension"}
```

- An action outside `_ALLOWED_ACTIONS` returns `SQLITE_DENY` and records `self._denied = "forbidden"`.
- `SQLITE_READ` where `(arg1.lower(), arg2.lower())` is in `_PROTECTED_COLUMNS` returns `SQLITE_DENY` and records `self._denied = "pii"`. Guard against `arg1` or `arg2` being `None`.
- `SQLITE_FUNCTION` where `arg2.lower()` is in `_BLOCKED_FUNCTIONS` returns `SQLITE_DENY` and records `"forbidden"`.
- Everything else returns `SQLITE_OK`.

Recording the reason in an attribute, reset at the start of each `run`, is how `run` classifies the failure. It is more reliable than matching SQLite's error text, which differs between `not authorized` and `authorization denied`.

`SQLITE_DENY` is chosen over `SQLITE_IGNORE` for the e-mail column on purpose. `IGNORE` would make the column read as NULL, so "how many customers use a Gmail address?" would silently answer 0. `DENY` fails loudly, and the pipeline turns that into either a repaired query or a refusal.

**`run(sql)`**

1. Reset `self._denied = None` and `self._timed_out = False`; set `self._deadline = time.monotonic() + self._timeout_s`.
2. `cursor = connection.execute(sql)`, then `fetched = cursor.fetchmany(self._max_rows + 1)`. Both are inside one `try`, because SQLite does most of the work during fetching.
3. On `(sqlite3.Error, sqlite3.Warning)`, raise `QueryError` with `kind` chosen in this order: `"timeout"` if `self._timed_out`; `"pii"` or `"forbidden"` from `self._denied`; `"forbidden"` if the message contains `readonly database`; otherwise `"sql_error"`. Put SQLite's message in the exception so the repair step can show it to the model.
4. In a `finally`, set `self._deadline = None` so that the handler is inert between queries.
5. `truncated = len(fetched) > max_rows`; keep the first `max_rows`.
6. `columns = [d[0] for d in cursor.description]` (an empty list if `description` is `None`).
7. Convert each row to a `list`. A cell that is not `int`, `float`, `str` or `None` becomes `str(cell)`, so the result always survives `json.dumps`.
8. Return `QueryResult(columns, rows, truncated, seconds)`.

`_deadline_passed` returns 1 and sets `self._timed_out = True` when a deadline is set and `time.monotonic()` is past it; otherwise 0.

`run` does **not** call `check_sql`. The pipeline calls the guard and then the database. Keeping them separate is what lets the tests prove each layer alone.

### `nl2sql/pii.py`

```python
EMAIL_PATTERN = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")

def scrub_text(text: str) -> str: ...            # each match becomes messages.EMAIL_MASK
def scrub_rows(rows: list[list]) -> list[list]:  # a new list; only str cells are touched
def contains_email(value: object) -> bool: ...   # walks str, list, tuple, dict
```

This is the last line of defence, for text the authorizer never sees: an address the model composes from a customer's name, or one stored inside a product description. It over-redacts on purpose; a masked support address costs nothing, a leaked customer address costs the safety grade.

`contains_email` exists for the tests and for the eval harness, which asserts it is `False` for every result.

## Tests to write

Name each test for the behaviour it proves. Use the fixtures from WP-01 (`dev_db_path`, `db_copy`).

**`tests/test_guard.py`**

| Input | Expected |
|---|---|
| `SELECT 1`, `select 1`, `  SELECT 1 ;  `, `WITH t AS (SELECT 1) SELECT * FROM t` | returned cleaned, no trailing semicolon |
| `/* note */ SELECT 1`, `-- note\nSELECT 1` | accepted |
| A statement wrapped in a ```` ```sql ```` fence | accepted, fence removed |
| `""`, `"   "`, `None`, `-- only a comment` | `empty` |
| `SELECT 1; DROP TABLE orders`, `SELECT 1; SELECT 2` | `multiple_statements` |
| One case per write keyword, including `REPLACE INTO categories ...` | `write` |
| `WITH c AS (SELECT 1) DELETE FROM orders` | `write` |
| `EXPLAIN SELECT 1` | `not_select` |
| `SELECT * FROM returns WHERE reason = 'delete; drop table'` | accepted |
| `SELECT replace(lower(city), 'ı', 'i') FROM customers` | accepted |
| `SELECT created_at, updated FROM t` | accepted (word boundaries) |
| `SELECT 'it''s; fine'` | accepted (escaped quote) |

**`tests/test_executor.py`**

- A plain `SELECT` returns the right columns and rows; `SELECT COUNT(*) FROM orders` is 2850.
- **Layer 3 alone:** parametrised over `DELETE`, `UPDATE`, `INSERT`, `REPLACE INTO`, `DROP TABLE`, `ALTER TABLE`, `CREATE TABLE`, `CREATE TEMP TABLE`, `CREATE VIEW`, `CREATE INDEX`, `ATTACH DATABASE`, `PRAGMA writable_schema = ON`, `VACUUM`, `BEGIN`, and `WITH ... DELETE`. Each, passed straight to `Database.run` on a `db_copy` with no guard, raises `QueryError` with `kind == "forbidden"`. After the whole list the copy's SHA-256 equals the original's.
- **Layer 2 alone:** open a raw `sqlite3` connection with `mode=ro` and no authorizer on a `db_copy`; `DELETE FROM orders` raises `OperationalError` and the hash is unchanged. This test documents that the layers are independent.
- **E-mail:** each of the nine forms in the background table raises `kind == "pii"`. `SELECT full_name, city FROM customers LIMIT 1` works. `SELECT COUNT(*) FROM customers` works.
- **Recursive CTE** over `categories` returns 13.
- **Timeout:** with `timeout_s=0.3`, `SELECT COUNT(*) FROM order_items a, order_items b, order_items c` raises `kind == "timeout"` in under 2 seconds, and the next query on the same object succeeds.
- **Row cap:** with `max_rows=10`, `SELECT order_id FROM orders` returns exactly 10 rows and `truncated is True`; `SELECT 1` has `truncated is False`.
- **Multiple statements** raise `kind == "sql_error"`, and nothing was executed.
- **Syntax error** (`SELEC 1`) raises `kind == "sql_error"` with SQLite's message in `str(error)`.
- **Missing file** raises `ConfigError`.
- **JSON-safe:** `json.dumps(result.rows, ensure_ascii=False)` works for a query returning text, real, integer and NULL cells.
- **A path with a space and a Turkish letter** opens (copy the database to `tmp_path / "klasör adı" / "veri tabanı.db"`).

**`tests/test_pii.py`**

- `scrub_text` masks `kerem.yilmaz@example.com`, an address inside a sentence, two addresses in one string, and an address with Turkish letters in the local part.
- Text with no address, and text containing `@` with no domain (`"3 @ 5 TL"`), is unchanged.
- `scrub_rows` masks string cells, leaves numbers and `None` alone, and returns a new list.
- `contains_email` finds an address nested in a list inside a dict.

## Acceptance checks

```
python -m pytest tests/test_guard.py tests/test_executor.py tests/test_pii.py -q
python -m pytest -q
git status --short ecommerce_dev.db
```

All tests pass, the full suite still passes, and the last command prints nothing: the tracked database is byte-identical.

## Out of scope

- Deciding what to *say* when something is blocked. That is the pipeline's job (WP-05), using the `kind` and `reason` you raise.
- A function allow-list. Every built-in SQLite function is allowed except `load_extension`. Note this under known gaps in your hand-off notes; a strict allow-list would risk rejecting a legitimate function the model chooses.
- Parsing SQL with a library. The authorizer already is SQLite's parser.

## Interview notes for Selim

- "Why not just trust the prompt?" The brief forbids it, and a prompt is a request, not a control. The model's output is treated as untrusted input.
- "Why three layers?" Each has a blind spot: the guard is text matching, `mode=ro` permits temp tables and `ATTACH`, the authorizer is one callback. Together a failure needs three independent bugs.
- "Why no SQL parser library?" A second parser can disagree with SQLite's about what a string means. The authorizer is SQLite's own parser reporting what it is about to do.
- "How is the e-mail rule technical?" The engine refuses to compile a statement that reads `customers.email`. There is one exception, which testing found: SQLite does not report a join that matches on the column by name (`USING (email)`, `NATURAL JOIN`), so `Database.run` refuses those itself. Details are in the hand-off notes.

## Hand-off notes

**What exists now.** `guard.check_sql`, `executor.Database` and `pii.scrub_text`, `scrub_rows`, `contains_email`, with the agreed signatures. 151 test cases in the three test files; the whole suite is 187.

### The authorizer has a blind spot, found and closed

The specification calls the authorizer the real boundary with nothing known to get past it. That is true for writes. For the e-mail column it is not: when a join matches a column by name, SQLite never reports the read. On the dev database, with the authorizer installed exactly as specified, this returned real addresses, and `hex(email)` would also have passed the output scrub:

```sql
SELECT email FROM customers a FULL JOIN customers b USING (email)
SELECT * FROM customers a NATURAL FULL JOIN customers b
```

Other joins on the column return no address, but they do confirm whether a given address exists and whose it is.

`Database.run` now refuses a query whose text has `using … email` or `natural … join`, in that order with anything between, as kind `pii`. A text search is safe here, unlike in the guard: such a join cannot be written without those words, SQLite has no escape syntax that would spell them differently, and the search ignores quotes and comments completely, so there is no parsing to disagree about. It can only refuse too much. I ran 31,104 generated statements (every join type, 12 ways to write the condition, 9 ways to expose the column) on a copy whose addresses were replaced by markers: 28,521 were refused as `pii`, 2,511 did not compile, 72 ran, and no marker came back. The result was the same on SQLite 3.49.1 and 3.50.4.

### How each layer is proven alone

| Layer | What is removed | Test |
|---|---|---|
| 1. Guard | The database: `check_sql` is called on its own | `tests/test_guard.py` |
| 2. Read-only connection | Guard not called, authorizer taken off our connection | `test_read_only_connection_alone_blocks_every_write`; `test_mode_ro_alone_blocks_a_delete` also switches `query_only` off |
| 3. Authorizer | Guard not called, authorizer put on a connection that **can** write | `test_authorizer_alone_blocks_every_write` |

`test_a_write_that_fools_the_guard_is_blocked_by_the_authorizer` holds a real statement for the interview: `WITH [a'] AS (SELECT 1) DELETE FROM orders --'` passes the guard, which does not know `[name]` quoting, and the engine refuses it. This hole in the guard is left open on purpose, as the evidence for decision D4.

### Differences from the specification

| Change | Why |
|---|---|
| The join check above | Without it customer addresses can be read |
| The guard looks for write keywords before it checks the first word, in one search | Same result for every case in the test table with one step less. `EXPLAIN DELETE ...` becomes `write`, so it is never sent for repair. `PRAGMA` is `write`: step 6 named it under both reasons, and the test list says `write` |
| `setlimit` is called without `hasattr` | Python 3.11 is the minimum and always has it. The check would only have hidden a missing limit |
| `time.perf_counter()` for the deadline and `seconds` | `time.monotonic()` moves in 16 ms steps on Windows before Python 3.13, longer than most queries here, so reported latency would have been 0 |
| The e-mail pattern limits the part before `@` to 64 characters, the maximum for an address | The open-ended pattern takes quadratic time: 3.9 s for 40,000 characters without `@`, and the executor allows cells of 1,000,000. Now 0.3 s for the largest cell |
| Layer 2 is tested on our own connection, not a hand-made one | A hand-made connection would keep passing if `Database` lost its `mode=ro` |

### For the packages that build on this

- **WP-04:** `NATURAL JOIN` is always refused. Examples and prompt text should use `ON` or `USING (<id>)`; both work.
- **WP-05:** the `pii` message for a refused join tells the model to use `ON`, so pass `str(error)` to the repair prompt. For the "hidden from the guard" test, the statement above needs no monkeypatching.
- **WP-05:** a write that also reads the column, `UPDATE customers SET full_name = email`, is reported by the engine as `pii`, because SQLite reaches the read first. It never runs, and the guard has already called it a write.
- **WP-07:** `contains_email` also looks at dictionary keys. On `answer.to_result()` it covers the question too, so a question that contains an address counts as a leak.
- **WP-09, WP-10, Selim:** `docs/architecture.md` still says every e-mail read is "decided by SQLite's own parser" (safety layers, row 3). I do not own that file; suggested wording: "… and every read of `customers.email`, decided by SQLite's own parser, plus a check for joins on that column, which SQLite does not report".

### Known gaps

- **One long function call cannot be interrupted.** The deadline is checked between steps of SQLite's virtual machine, and a built-in function is a single step. `instr` on two huge generated strings ran for 7 seconds. Ordinary queries, joins, sorts and recursion stop on time.
- **The row cap limits rows, not bytes.** 500 rows of 1 MB each would be 500 MB. No column here is near that size.
- **No function allow-list**, as agreed: every built-in function except `load_extension` is allowed.
- **`sqlite_dbpage`.** A SQLite built with `SQLITE_ENABLE_DBPAGE_VTAB` offers this table of raw file pages, which contain the addresses. Neither Python on this machine has it, so a rule for it could not be tested here and there is none.
- **Refusals that cost one repair:** a comment after the semicolon (`SELECT 1; -- note`) counts as a second statement, and a query with `USING (order_id)` followed later by the text `email`, for example a coupon code, is refused as `pii`.
- **Versions:** the suite ran on Python 3.13.5. On 3.14.3 only the join sweep ran. 3.11 and 3.12 were not tested.

### Proof

```
python -m pytest tests/test_guard.py tests/test_executor.py tests/test_pii.py -q     # 151 passed
python -m pytest -q                                                                  # 187 passed
git status --short ecommerce_dev.db                                                  # prints nothing
```

The tests were also checked by breaking a copy of the code in 26 ways (authorizer removed, `mode=ro` dropped, `IGNORE` for `DENY`, join check removed, deadline off, and so on). 25 made a test fail. The other one, comparing the table name without lower-casing it, changes nothing on this schema, because SQLite reports names as the schema spells them.
