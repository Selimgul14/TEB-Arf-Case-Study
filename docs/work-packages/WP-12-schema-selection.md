# WP-12: Schema selection

**Status:** todo
**Depends on:** WP-08 merged. Its final runs are the baseline, and its report gets a section from you
**Wave:** 6, after WP-08 and before WP-10. Optional: WP-10 can ship without it
**Estimated effort:** 2–3 hours of work, plus about 130 model calls if the live runs are made
**Grading weight this serves:** bonus ("give the model only the schema of the tables relevant to the question"), and measurement (20%): it adds a metric that scores the selection step apart from the final answer

## Goal

Build per-question table selection as a switch, measure what it saves and what it risks, and report the numbers. **The default stays the full schema.** The hidden test is 30% of the grade and tokens cost nothing on the free tier, so a small saving cannot pay for one dropped table.

The deliverable is the measurement. "I built it, measured it, and left it off, for these numbers" is a complete answer to the bonus item, and a stronger one than switching it on unmeasured.

## What to expect

The planner measured the prompt and ran a prototype on both databases before writing this. Your implementation should land close to these numbers; if it does not, find out why before going on.

**Where the planning prompt's characters go** (dev database, whole few-shot bank, 24,425 characters):

| Part | Characters | Share |
|---|---|---|
| Few-shot bank, 13 examples | 8,365 | 34% |
| Rules, patterns, result shape, actions, default readings | 10,426 | 43% |
| Database description | 3,988 | 16% |
| of which the six table sections | 2,311 | 9% |
| of which category tree, city spellings, dates | 1,508 | 6% |
| Fixed behaviour examples and headings | 1,646 | 7% |

So selection can remove about 12% of the prompt at the very most: every table section but one, the category tree and the city spellings. The example bank is twice the size of the whole database description, so choosing examples (`NL2SQL_FEWSHOT_K`, built in WP-04, with its experiment in WP-08) is the bigger lever.

**The prototype,** scored on the 28 gold queries and the 13 few-shot examples:

| | Dev | Variant |
|---|---|---|
| Questions where every needed table was kept | 41 of 41 | 41 of 41 |
| Tables kept, average | 2.5 of 6 | 2.5 of 6 |
| Prompt characters removed, average | 8.7% | 8.3% |

The first version of the prototype scored 38 of 41. All three misses were rates and averages whose denominator lives in another table ("İade oranımız yüzde kaç?" needs the order lines too). Two rules in the specification below closed them. Expect your own first version to miss in the same way.

**One more thing limits the effect.** The rules, patterns and examples still name every table and most columns. A model that is not shown the `returns` table can still write a query against it from the net-revenue pattern. So accuracy may hold even when the selection is wrong, and the saving stays small either way.

## Files you own

| File | Job |
|---|---|
| `nl2sql/schema_select.py` | New. Chooses the tables for one question |
| `eval/table_recall.py` | New. Scores the selection without calling the model |
| `eval/fresh_questions.json` | New. Fifteen questions written after the selector is frozen |
| `tests/test_schema_select.py`, `tests/test_table_recall.py` | New |
| `eval/runs/table-recall/`, `eval/runs/dev-select/`, `eval/runs/variant-select/` | New run output |

Changes to existing files, each as small as it can be and listed in your hand-off notes:

- `nl2sql/schema.py`: `describe_database` gains an optional `tables` argument.
- `nl2sql/config.py`: one setting.
- `nl2sql/pipeline.py`: the selector is called when the setting asks for it.
- `tests/test_schema.py`, `tests/test_pipeline.py`, `tests/test_contracts.py`: new tests; existing ones stay as they are.
- `.env.example`, the Configuration table and D20 in `docs/architecture.md`, the import diagram in `nl2sql/CLAUDE.md`.
- `docs/degerlendirme-raporu.md`: one subsection under "Deneyler".

## Decisions already made

| Decision | Why | Cost |
|---|---|---|
| Selection uses no model call | A third call per question is half again as much quota, and with 4 seconds between calls to one model it adds that to every answer. Selection must be cheaper than what it saves | Word matching is cruder than a model's judgement |
| When the selector cannot decide, it keeps the table | The same rule as the safety layer, turned around: a table too many costs a few hundred characters, a table too few costs the answer | It prunes less than it could |
| Selection is scored on its own, before any model call | A wrong answer after selection has two possible causes. Scoring the selection alone tells them apart, and it costs no quota | One more script |
| The words that point at a table are written by hand; every value is read from the database | The table names are English and the questions Turkish, so something must connect "iade" to `returns`. That knowledge is about the schema, which the hidden database shares. Category, city, product and customer names differ there, so they are read at run time | A new table would need a new line of words |
| `Trace` is not changed | It is a frozen contract. The selection is a pure function of the question and the database, so any tool can recompute it | The trace of a live run does not show which tables were sent |

## Specification

### 1. The setting

`Settings.schema_mode: str = "full"`, read from `NL2SQL_SCHEMA_MODE`. The only other value is `"selected"`. Anything else raises `ConfigError(messages.BAD_SETTING...)`.

### 2. `nl2sql/schema_select.py`

A leaf module: it imports from `nl2sql.turkish` and the standard library only.

```python
class TableSelector:
    """Chooses the tables one question needs. Reads the database once."""

    def __init__(self, path: str) -> None: ...

    def select(self, text: str) -> list[str]:
        """The tables to describe for this text, in the database's own order.
        All of them when nothing in the text points at any table."""
```

**What `__init__` reads,** on a plain connection opened with `mode=ro`, with fixed queries that contain no user input, as `schema.py` does:

- the table names, from `sqlite_master`;
- the foreign keys, from `PRAGMA foreign_key_list`, as an undirected graph of tables;
- the values a question may quote, folded with `fold_tr`:

  ```python
  # Columns whose values an employee may type into a question. customers.email is not here
  # and must never be: this module reads the database without the authorizer.
  _QUOTABLE = (
      ("categories", "name"),
      ("customers", "city"),
      ("customers", "full_name"),
      ("products", "name"),
      ("orders", "coupon_code"),
  )
  ```

  Skip values shorter than 4 folded characters. A three-letter coupon code would match inside ordinary words.

Close the connection before `__init__` returns. Only table names ever leave this module. The values stay in memory and are never put in a prompt.

**What `select` does,** in order:

1. **Fold.** `folded = " " + fold_tr(text) + " "`.
2. **Words.** A table is chosen when one of its stems occurs in `folded`. Matching is by substring, because Turkish adds its endings to the stem ("müşterilerimizin"). Start from this list and extend it only for a reason you can state:

   ```python
   _STEMS = {
       "customers": ("musteri", "sehir", "uye", "kayitli", "hesab"),
       "orders": ("siparis", "kupon", "kargo", "iptal", "teslim"),
       "order_items": ("ciro", "satis", "satan", "satil", "gelir", "harca", "adet",
                       "indirim", "sepet", "tutar"),
       "products": ("urun", "satista", "fiyat"),
       "categories": ("kategori",),
       "returns": ("iade", "net ciro", "geri odeme"),
   }
   ```

3. **Values.** A table is chosen when one of its stored values occurs in `folded`: a category name, a city, a product name, a customer's name, a coupon code.
4. **A name we do not hold.** A word that starts with a capital letter, is not the first word, is not a month name, and is not part of any stored value may be a customer or a product that does not exist. Keep `customers` and `products`. Without this rule, "Kerem Yılmaz kaç sipariş verdi?" on a database with no such customer would be shown `orders` alone.
5. **Tables that never stand alone.** Apply until nothing changes:

   ```python
   _NEEDS = {
       "order_items": ("orders",),        # the order's status decides whether a line counts
       "categories": ("products",),       # a category matters through its products
       "returns": ("order_items",),       # rates and net revenue divide by, or subtract from, the lines
   }
   ```

6. **Join paths.** For every two chosen tables, add the tables on the shortest foreign-key path between them (breadth-first search over the graph from `__init__`). `customers` and `returns` together bring in `orders` and `order_items`.
7. **Nothing chosen:** return every table.

Iterate in sorted order wherever a set is walked, so that the same question always gives the same list.

The pipeline passes the question and, in a clarification round, the earlier turns as one text: the reply to a clarifying question often carries the word that names the table.

### 3. `describe_database(path, tables=None)`

- `tables=None`, the default, returns exactly the text it returns today. Every existing caller and test is untouched.
- With `tables`, only those table sections are written. The category tree appears only when `categories` is among them, and the city spellings only when `customers` is. The dates section always appears: it is short, and relative dates need it.
- When at least one table is left out, add one line after the table sections:

  `Other tables in this database, not described because this question does not seem to need them: categories, returns.`

  Without it, a question the selector misjudged looks to the model like data the company does not hold, and it refuses. A wrong refusal is worse than a query that fails and is repaired.
- Passing every table gives the same text as passing `None`.

### 4. The pipeline

In `Assistant.__init__`, create a `TableSelector` only when `settings.schema_mode == "selected"`. In `_run_steps`, when there is one, build the description for this question and pass it to `plan_messages` and `repair_messages` in place of the stored one:

```python
schema_text = self._schema_text
if self._selector is not None:
    wanted = self._selector.select(f"{question} {context or ''}")
    schema_text = describe_database(self._db_path, wanted)
```

`Assistant` does not keep the database path today; store it in `__init__`. Describing the database again costs about 6 ms per question. That is cheaper to explain than a cache of sections.

**With the default setting, the prompt must not change by one character.** The final evaluation runs were made with it, and the graders will run it. A test pins this.

### 5. `eval/table_recall.py`

```
python -m eval.table_recall --db ecommerce_dev.db --out eval/runs/table-recall/dev.md
```

For every SQL question in `eval/questions.json`, every example in the few-shot bank, and every entry of `eval/fresh_questions.json`:

1. **Needed tables.** Ask SQLite. Set an authorizer on a read-only connection that records the table of every `SQLITE_READ` action, run `EXPLAIN <gold SQL>` so the statement is compiled and nothing is executed, and keep the names that are real tables. The planner ran this on all 28 gold queries: names of CTEs never appear, so no SQL parsing is needed. For a question with `accepted_sql` alternatives, the needed set is the union over all of them.
2. **Kept tables.** `TableSelector(db).select(question)`.
3. **A miss** is a needed table that was not kept.

Write a Markdown file with one line per question (id, needed, kept, missing) and these totals, separately for the three groups (evaluation set, few-shot bank, fresh questions):

- questions with no miss, out of how many;
- tables kept on average;
- characters of the database description removed on average, and the same as a share of the whole planning prompt.

The command exits with 0 whatever it finds. It reports; the tests decide what is a failure.

### 6. Fresh questions: an honest estimate

The stems in step 2 are written with the evaluation questions in view, so a perfect score on those questions proves little. To estimate the selector on wording it has not seen:

1. **Freeze** the selector: commit it.
2. Write **15 new questions** in `eval/fresh_questions.json`, each with the tables it needs, chosen by reading the schema and not by running the selector. Use wording the evaluation set and the few-shot bank do not use: other verbs, other measures, questions without the obvious noun ("Geçen çeyrekte en çok para bırakan kim?").
3. Run the recall script and **report the result as it is.** If you then improve the selector because of a miss, say so in the report, and say that the fresh score is no longer fresh.

Format: `[{"id": "F01", "question": "...", "tables": ["orders", "order_items"]}, ...]`.

### 7. Live runs, when the quota allows

With the configuration of WP-08's final runs, the cache off, and `NL2SQL_SCHEMA_MODE=selected`:

```
python -m eval.run_eval --db ecommerce_dev.db --name dev-select
python -m eval.run_eval --db eval/variant.db --name variant-select
```

Compare with `dev-final` and `variant-final`: strict and lenient accuracy, behaviour cases, median input tokens per question, estimated cost per question, median latency. Fill in the `Teşhis:` line of every question that passed in the final run and fails here, and say whether the selector dropped a table that question needed.

One question's difference is inside the run-to-run variation WP-08 measured. Say that next to the numbers.

If the quota does not allow these runs, the report says they were not made and rests on the recall numbers. Do not make them with the cache on.

Check the remaining quota before you start: WP-08's hand-off notes record what a day allows, and WP-10's final check needs some too.

### 8. The report and the documents

- **`docs/degerlendirme-raporu.md`:** a subsection "Şema seçimi" under "Deneyler", in Turkish and in Selim's voice (`docs/CLAUDE.md`). It gives the size table, recall on the three groups for both databases, the live comparison or the statement that it was not run, and the conclusion: the default stays the full schema, with the reason, and at 200 tables the same step becomes necessary, with a pointer to the design note. Every number names the file it came from.
- **`docs/architecture.md`:** rewrite D20 with the numbers, add `NL2SQL_SCHEMA_MODE` to the Configuration table, and check the `schema_select.py` row in the Modules table.
- **`.env.example`:** the new variable, commented out, with one line of explanation.

## Tests

All offline. Tests that need other data copy the dev database to `tmp_path` and change the copy.

**`tests/test_schema_select.py`**

| Test | Expect |
|---|---|
| A stem chooses its table | "Kaç iade var?" includes `returns` |
| Endings do not hide a stem | "Müşterilerimizin sayısı" includes `customers` |
| A value from the database chooses its table | on a copy where one category is renamed to a word that appears nowhere in this module, a question with that word includes `categories`. This is the test that the selector generalises |
| Short values are ignored | on a copy with a 3-letter coupon code, a question containing those letters inside another word does not choose `orders` for that reason |
| Tables that never stand alone | "Toplam ciro" gives `order_items` and `orders`; "Kategori sayısı" includes `products`; "İade oranı" includes `order_items` and `orders` |
| Join paths | a question about customers and returns includes `orders` and `order_items` |
| An unknown name | "Zzyzx Qwerty kaç sipariş verdi?" includes `customers` and `products` |
| A month is not a name | "2025 yılının Mart ayında kaç sipariş verildi?" gives `orders` alone |
| Nothing matches | "Merhaba" returns all six tables |
| Stable | the same question twice gives the same list, in the database's table order |
| The e-mail column is never read | `("customers", "email")` is not in `_QUOTABLE`. And SQLite confirms it: replace `sqlite3.connect`, as this module sees it, with a wrapper that puts a recording authorizer on the new connection, build a `TableSelector`, and check that no recorded read names `customers.email` |

**`tests/test_schema.py`, added**

| Test | Expect |
|---|---|
| The default is unchanged | `describe_database(db) == describe_database(db, None)`, and passing all six tables gives the same text |
| Only the chosen tables | with `["orders"]`: the `orders (` section is there; `customers (`, `## Category tree` and `## City spellings` are not; `## Dates` is |
| The left-out line | names exactly the tables that were left out, and is absent when none were |
| The protected column | the word `email` appears only in the sentence about the protected column, and only when `customers` is chosen |

**`tests/test_pipeline.py`, added**

| Test | Expect |
|---|---|
| The default prompt is untouched | with default settings, the `system` text the fake LLM received equals `plan_messages(question, describe_database(db), select_examples(question, 0))[0]` |
| Selection reaches the prompt | with `schema_mode="selected"` and a question about returns: the `system` text contains `returns (` and does not contain `customers (` |
| A repair keeps the same selection | first plan fails with a SQL error: the second call's `system` text equals the first's |

**`tests/test_contracts.py`, added:** `NL2SQL_SCHEMA_MODE=selected` is read; an unknown value raises `ConfigError`.

**`tests/test_table_recall.py`**

| Test | Expect |
|---|---|
| Needed tables come from SQLite | for `WITH t AS (SELECT order_id FROM orders) SELECT COUNT(*) FROM t JOIN order_items oi ON oi.order_id = t.order_id`: exactly `orders` and `order_items`, without `t` |
| Nothing is executed | on `db_copy`, asking for the needed tables of a `DELETE` statement leaves the file's SHA-256 unchanged |
| The evaluation set has no miss | on the dev database, every SQL question in `eval/questions.json` and every few-shot example keeps all its needed tables. From now on, an evaluation question the selector cannot handle turns this test red |
| The fresh file is well formed | every entry has `id`, `question` and `tables`, and every table exists. This test does **not** require a perfect score: a miss there is a finding to report |

## Acceptance checks

- `python -m pytest -q` is green, and no existing test was edited.
- With the default settings, `python ask.py --db ecommerce_dev.db --batch sample_questions.json --out results.json` behaves as before, and the pinned-prompt test passes.
- `eval/runs/table-recall/dev.md` and `variant.md` are committed. The evaluation set and the few-shot bank have no miss on either database.
- `eval/fresh_questions.json` has 15 questions, written after the commit that froze the selector. `git log` shows that order.
- `dev-select` and `variant-select` are committed with the cache off, or the report says they were not run.
- The report has its "Şema seçimi" subsection, and three numbers picked from it match their files.
- `Settings.schema_mode` defaults to `"full"`.
- `grep` finds no category, city, product or customer name from the dev database in `nl2sql/schema_select.py`.

## Out of scope

- **Switching it on by default.** If your numbers argue for it, put the argument in your hand-off notes. The decision is Selim's.
- **Selection by a model call or by embeddings.** The decisions table says why. Name them in the report as what a 200-table system would use.
- **Pruning columns, rules, patterns or examples.**
- **Changing the stems to make the fresh questions pass,** unless the report says that you did.

## Interview notes for Selim

- **"The brief suggests pruning the schema. Did you?"** Yes, as a switch, and it is off. The database description is 16% of the prompt and the six table sections 9%. Selection keeps 2.5 of 6 tables on average and removes about 9% of the prompt. On the free tier that saves nothing, and a dropped table loses the answer.
- **"How do you know the selector is any good?"** It has its own score: for each question, SQLite's compiler reports which tables the gold query reads, and the selector must keep all of them. That check needs no model call. On questions it was tuned on, it scores 100%, which says little, so there are 15 questions written after it was frozen. Give that number, whatever it is.
- **"Why not ask the model which tables it needs?"** It would be a third call per question on a quota that counts calls, and four more seconds of pacing.
- **"What carries over to 200 tables?"** The shape: choose tables, complete the join paths from the foreign keys, keep everything when unsure, and score that step separately. The hand-written word list does not carry over; there it becomes a search over table and column descriptions.
- **"Where is the real saving, then?"** The example bank is 34% of the prompt. Sending the four most similar examples in place of all thirteen would remove about 24% of it, twice what selection can at best. Quote the few-shot experiment in WP-08 for what that does to accuracy, if it was run.

## Hand-off notes

_Fill in when done: the recall numbers for the three groups on both databases, the fresh-question misses and what caused them, whether the live runs were made and their numbers, every stem you added and why, each change outside your own files, and how many model calls you spent._
