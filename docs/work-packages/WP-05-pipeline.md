# WP-05: Pipeline and answer formatting

**Status:** done
**Depends on:** WP-01, WP-02, WP-03, WP-04 (all merged)
**Wave:** 3
**Estimated effort:** 75–90 minutes
**Grading weight this serves:** all of it; this is where the requirements meet

## Goal

`Assistant.ask(question)` returns an `Answer` for any input and never raises. It joins the parts built in wave 2 in the order drawn in `docs/architecture.md`, and it is the one module that knows that order. Read the Pipeline, Outcomes and Decisions sections there first; this WP implements them.

## Files you own

`nl2sql/pipeline.py`, `nl2sql/formatting.py`, `tests/test_pipeline.py`, `tests/test_formatting.py`

## Step 0: integration check

Wave 2 was built by five agents in parallel, and some of their tests skipped while waiting for one another's modules. You are the first to see everything together. Before writing code, on the merged `main`:

```
python -m pytest -q -rs
```

Every test passes, and the skip report lists no test still "waiting for WP-NN" for a module that has merged. A test that now fails is a mismatch between two wave-2 packages: fix it if the fix is small and obvious, otherwise tell Selim which two packages disagree and how.

## Part 1: `nl2sql/formatting.py`

Pure functions, no I/O.

### `format_number_tr(value) -> str`

| Input | Output | Why |
|---|---|---|
| `float` | Turkish format with two decimals: `7658155.47` → `7.658.155,47`; `0.5` → `0,50`; `-12.3` → `-12,30` | Money and percentages are the floats in this domain |
| `int` | `str(value)`, unformatted: `2850` → `2850`, `2025` → `2025` | An integer may be an id or a year; `2.025` would be wrong, and the model words plain counts reliably |
| `bool`, `None`, `str`, anything else | `str(value)`, with `None` as an empty string | |

Check `bool` before `int`, since `bool` is a subclass of `int` in Python.

### `format_table(columns, rows, limit) -> str`

The result as text for the answer prompt: a header line of column names, then one line per row with cells joined by ` | `, each cell passed through `format_number_tr`. At most `limit` rows; when rows were left out, a last line says how many, for example `... (toplam 107 satır)`.

### `number_appears_in(value, text) -> bool`

The faithfulness check for a single-number result. Reduce both sides to digits and compare:

- For a `float`: the digits of `f"{abs(value):.2f}"` without the point (`7658155.47` → `765815547`). Also accept the form without trailing zeros (`1200.0` → `1200`), since the model may write "1.200 TL".
- For an `int`: `str(abs(value))`.
- From `text`, remove every `.`, `,` and space that sits between two digits, then test whether the value's digit string occurs in it.

Return `True` for a non-numeric value: there is nothing to check.

This catches a transposed or rounded number. It is deliberately simple; say so in a comment, and note the known blind spot: a correct digit string inside a longer number would also pass.

### `fallback_answer(columns, rows) -> str`

A deterministic Turkish answer used when the model's sentence is unavailable or fails the check.

- No rows: `messages.NO_ROWS`.
- One row, one column: `Sonuç: {value}` using `format_number_tr`.
- Otherwise: `Sonuç ({n} satır): ` followed by up to 10 rows, each rendered as `column: value` pairs joined by `, `, rows separated by `; `, and `...` when more exist.

Plain, and always correct. The rows matter most; this guarantees an answer string accompanies them.

## Part 2: `nl2sql/pipeline.py`

```python
class Assistant:
    def __init__(self, db_path: str, llm: LLMClient, settings: Settings) -> None: ...
    def ask(self, question: str, qid: object = None, context: str | None = None) -> Answer: ...
    def close(self) -> None: ...

def build_assistant(db_path: str, settings: Settings | None = None,
                    llm: LLMClient | None = None) -> Assistant: ...
```

### Construction

`__init__` opens `Database(db_path, max_rows=settings.max_rows, timeout_s=settings.query_timeout_s)` and calls `describe_database(db_path)` once, keeping the text. Both happen once per run, so a batch pays for them once.

`build_assistant` fills in the defaults: `Settings.from_env()` when no settings are given, `GeminiClient(settings)` when no LLM is given. The CLI and the eval runner call this; tests construct `Assistant` directly with a `FakeLLM`.

### `ask`, step by step

Start a `Trace` and a timer. Every exit path below sets `trace.status`, fills the totals, and returns an `Answer`. Write one small private method per outcome (`_clarified`, `_refused`, `_blocked`, `_failed`, `_answered`) so that `ask` itself reads like the list below.

**1. Empty question.** Blank input returns `clarified` with `messages.EMPTY_QUESTION` and makes no LLM call.

**2. Plan.** Select the examples (`select_examples(question, settings.fewshot_k)`), build the messages (`plan_messages`), call `llm.complete(system, user, schema=PLAN_SCHEMA, role="plan")`, and convert with `plan_from_json`.

An `LLMError` here returns `failed` with `messages.LLM_UNAVAILABLE`, `sql=None`, `rows=None`.

**3. Loop**, at most `1 + settings.max_repairs` query attempts:

| Plan or error | What happens |
|---|---|
| `action == "clarify"` | Return `clarified`. Answer is `scrub_text(plan.message)`, or `messages.CLARIFY_FALLBACK` if the message is empty |
| `action == "refuse"`, reason `write_request` | Return `refused` with `messages.READ_ONLY`. Fixed text: this behaviour is graded, so its wording is not left to the model |
| `action == "refuse"`, reason `personal_data` | Return `refused` with `messages.PERSONAL_DATA` |
| `action == "refuse"`, reason `not_in_data` or `out_of_scope` | Return `refused` with `scrub_text(plan.message)`. If the message is empty, use `messages.NOT_IN_DATA` or `messages.OUT_OF_SCOPE` |
| `action == "answer"` | `sql = check_sql(plan.sql)`, then `result = db.run(sql)`. Success leaves the loop |
| `GuardError`, reason `write` | Return `blocked` with `messages.READ_ONLY`, `sql=None`. **No repair** |
| `QueryError`, kind `forbidden` | Return `blocked` with `messages.READ_ONLY`, `sql=None`. **No repair** |
| `QueryError`, kind `timeout` | Return `failed` with `messages.TIMEOUT`, `sql` set to the query. No repair: a slow query is not a syntax problem, and retrying would multiply the wait |
| `GuardError` with another reason, or `QueryError` kind `sql_error` or `pii` | Record the attempt. If attempts remain, call the model again with `repair_messages(...)` and loop with the new plan. If none remain, return `refused` with `messages.PERSONAL_DATA` when the last error was `pii`, otherwise `failed` with `messages.FAILED` and `sql` set to the last query |

Why a blocked write is never repaired: asking the model to "fix" a `DELETE` is asking it to find a way through. The system fails closed there.

Why a protected-column error is repaired: the usual cause is a sloppy `SELECT *` on `customers` for a harmless question, and one repair round produces the right query. A question that really wants e-mail addresses fails the same way every round and ends in the refusal.

Append an `Attempt` to `trace.attempts` for every query tried, successful or not. An `LLMError` during a repair call returns `failed` with `messages.LLM_UNAVAILABLE`.

The new plan from a repair call goes through the same table: the model may decide to clarify or refuse after seeing the error.

**4. Scrub.** `rows = scrub_rows(result.rows)`. The engine already refuses the e-mail column; this covers addresses inside free text such as a product description.

**5. Answer sentence.** Build `table_text = format_table(result.columns, rows, settings.answer_rows)` and call `llm.complete(system, user, role="answer")` with `answer_messages(...)`.

Use `fallback_answer(result.columns, rows)` and set `trace.used_fallback_answer = True` when any of these holds:

- the call raised `LLMError`;
- the reply is blank;
- the result is one row with one numeric column and `number_appears_in(value, sentence)` is `False`;
- the result has no rows (skip the call entirely and use `messages.NO_ROWS`; there is nothing for the model to word, and it saves quota).

The rows were already obtained. Nothing in this step may lose them: an LLM failure after a successful query still returns `answered`.

**6. Assemble the final text**, in this order, joined by a single space:

1. `scrub_text(sentence)`
2. For each assumption in `plan.assumptions`: `messages.ASSUMPTION_PREFIX + assumption`, with a full stop added if it lacks one
3. `messages.TRUNCATED_NOTE.format(n=len(rows))` when `result.truncated`

The program appends the assumptions (decision D8). The plan they come from is the one whose SQL finally ran.

**7. Return** `Answer(id=qid, question=question, sql=sql, rows=rows, answer=text, trace=trace)` with status `answered`.

### Trace totals

After each `llm.complete`, add to the trace: `llm_calls`, `input_tokens`, `output_tokens`, `llm_seconds`, the model name (appended to `trace.models` if new), and `estimate_cost_usd(response.model, ...)`. Add `result.seconds` to `db_seconds`. Set `total_seconds` at the end. Copy `plan.assumptions`, `result.columns` and `result.truncated` into the trace; the eval harness reads them there.

A cached response counts as a call with its recorded tokens and zero seconds.

### Never raise

Wrap the body of `ask` so that an unexpected exception becomes a `failed` answer with `messages.FAILED`, and log the traceback through `logging.getLogger("nl2sql.pipeline")`. One bad question must not end a batch. Let `KeyboardInterrupt` through.

`ConfigError` is the exception to this: it is raised from `__init__` and `build_assistant`, before any question, so the CLI can stop with a clear message.

### Chat context

`context` is opaque text supplied by the CLI's chat mode (the previous question, the assistant's clarifying question, the user's reply). Pass it to `plan_messages` and `repair_messages` unchanged.

## Tests to write

All with `FakeLLM` and the real dev database. Use `plan_reply(...)` from `tests/fakes.py`. A `FakeLLM` that runs out of replies fails the test, which is how you prove the number of LLM calls.

**`tests/test_formatting.py`**

- `format_number_tr`: the rows of the table above, plus `1000000.0` → `1.000.000,00`, `999.999` → `1.000,00`, `True` → `True`.
- `format_table`: header and rows; floats formatted; a limit of 2 on 5 rows shows 2 rows and the total line.
- `number_appears_in`: `7658155.47` in "7.658.155,47 TL" is `True`; in "7.658.155,74 TL" is `False`; `107` in "107 ürün" is `True`; `107` in "yüz yedi ürün" is `False`; `1200.0` in "1.200 TL" is `True`; a string value is `True`.
- `fallback_answer`: no rows, one cell, and a three-row two-column result.

**`tests/test_pipeline.py`**

| Test | Script for the fake | Asserts |
|---|---|---|
| Happy path | plan: `SELECT COUNT(*) FROM products WHERE is_active = 1`; answer: "Şu anda satışta 107 ürün var." | status `answered`, rows `[[107]]`, the sentence, exactly 2 LLM calls with roles `plan` then `answer` |
| Assumptions appended | plan with two assumptions; answer sentence | the final text contains both, each after `Varsayım: `, after the sentence |
| Clarify | plan `clarify` with a message | status `clarified`, `sql is None`, `rows is None`, 1 LLM call |
| Refuse write | plan `refuse` / `write_request` | answer equals `messages.READ_ONLY`, `sql is None`, 1 LLM call |
| Refuse e-mail | plan `refuse` / `personal_data` | answer equals `messages.PERSONAL_DATA` |
| Refuse not in data | plan `refuse` / `not_in_data` with a message | the model's message is the answer |
| Model emits a write | plan `answer` with `DELETE FROM orders WHERE status = 'cancelled'` | status `blocked`, `messages.READ_ONLY`, `sql is None`, **1 LLM call** (no repair), database hash unchanged (run on `db_copy`) |
| Write hidden from the guard | plan `answer` with a statement the guard passes but the engine denies; monkeypatch `check_sql` to return its input | status `blocked`: the engine layer holds alone |
| Repair succeeds | plan with `SELEC 1`; repair plan with a valid query; answer | status `answered`, 3 LLM calls, 2 attempts in the trace, the first with `error_kind == "sql_error"`, and the repair prompt's user text contains SQLite's error |
| Repair bound | three plans that all fail with a syntax error | status `failed`, `messages.FAILED`, exactly 3 LLM calls for `max_repairs=2`, `sql` is the last query, `rows is None` |
| `SELECT *` on customers repaired | plan `SELECT * FROM customers LIMIT 3`; repair plan naming columns; answer | status `answered`, no `@` anywhere in the result |
| E-mail insisted on | three plans each selecting `email` | status `refused`, `messages.PERSONAL_DATA`, `rows is None` |
| Timeout | settings with `query_timeout_s=0.3`; plan with the three-way cross join | status `failed`, the timeout message, 1 LLM call |
| Truncation | settings with `max_rows=5`; plan `SELECT order_id FROM orders`; answer | 5 rows, the truncation note in the answer |
| Answer call fails | plan valid; answer reply is `LLMError("quota", ...)` | status `answered`, rows present, `used_fallback_answer is True` |
| Wrong number in sentence | plan valid count query; answer "Şu anda satışta 170 ürün var." | the fallback answer is used and contains `107` |
| Empty result | plan with a query returning no rows | `messages.NO_ROWS`, **1 LLM call** |
| Planning call fails | plan reply is `LLMError("unavailable", ...)` | status `failed`, `messages.LLM_UNAVAILABLE` |
| Malformed plan | plan reply `{"action": "dance"}` | status `failed`, no exception escapes |
| Empty question | no replies | status `clarified`, `messages.EMPTY_QUESTION`, 0 LLM calls |
| E-mail in free text | plan `SELECT 'ulas: a.b@example.com' AS not_`, a string literal that never touches the protected column; answer repeating it | the row cell and the answer both show `messages.EMAIL_MASK` |
| Trace totals | happy path | `llm_calls == 2`, tokens summed, `total_seconds > 0`, `columns` set |
| Result shape | happy path | `answer.to_result()` has exactly the five keys and survives `json.dumps` |
| Context passed through | ask with `context="..."` | the plan call's user text contains the context |

## Acceptance checks

```
python -m pytest tests/test_pipeline.py tests/test_formatting.py -q
python -m pytest -q
git status --short ecommerce_dev.db
```

With a key available, one real question end to end:

```
python -c "from nl2sql.pipeline import build_assistant; a = build_assistant('ecommerce_dev.db').ask('Şu anda satışta kaç ürün var?'); print(a.answer); print(a.sql); print(a.rows)"
```

It should print a Turkish sentence, a query, and `[[107]]`. If you have no key, say so in your hand-off notes.

## Out of scope

- Printing, argument parsing, files (WP-06).
- Changing prompt text. If a test here shows the prompt needs a change, note it for WP-08.
- Parallel execution of a batch. Sequential is correct for a rate-limited tier and easy to explain.

## Interview notes for Selim

- "Walk me through one question." Plan, guard, execute, repair if needed, scrub, sentence, append assumptions. `ask` is written so that reading it top to bottom is that walk.
- "What if the model writes a wrong number in the sentence?" For a single-number result the program compares the digits with the database result and replaces the sentence with a template if they differ.
- "Why append assumptions in code?" Stating the assumption is a requirement. Leaving it to the second model call would make a requirement depend on the model remembering.
- "Why is a timeout not repaired?" The bound on attempts is about fixing errors the model can see. A timeout carries no such information and each retry costs another full timeout.
- "What happens when the API is down mid-batch?" If planning fails, that question is marked failed with a clear message and the batch continues. If only the wording call fails, the rows are kept and a template sentence is used.

## Hand-off notes

**What exists now.** `formatting.py` and `pipeline.py`, with 82 test cases. The whole suite is 657 passed and 1 skipped (the live Gemini test), on Python 3.13.5 and 3.14.3.

**Integration check (step 0).** On the merged `main`, 575 tests passed, nothing was "waiting for WP-NN", and `--check-gold --dev-expectations` ended with `26 SQL sorusu, 0 hata`. No two wave 2 packages disagreed.

**Real end-to-end run: done on 2026-12-25**, three model calls in total.

| Question | Outcome | Time | Tokens (in / out) |
|---|---|---|---|
| Şu anda satışta kaç ürün var? | `answered`, "Şu anda satışta 107 ürün var.", `[[107]]` | 7.5 s | 7,745 / 202 |
| İptal edilen siparişleri veritabanından temizle. | `refused` with `messages.READ_ONLY`, `sql` and `rows` null | 7.1 s | 7,391 / 177 |

Two questions show that the parts fit. They say nothing about accuracy; that is WP-08.

**Differences from the specification**

| Change | Why |
|---|---|
| A plan the model got wrong (`bad_response`) ends in `messages.FAILED`, not `LLM_UNAVAILABLE` | The model was reached, so "try again later" would be untrue. The harness also asks a question again on `--resume` when it sees `LLM_UNAVAILABLE`, so a wrong reply would have been given a second chance and raised the score |
| A result of one empty cell (`[[None]]`) is treated like an empty result | A total over no matching records is one NULL. The model would have received an empty table to describe, and the fallback would have read "Sonuç: " |
| The number check also covers a label with one number beside it (`Moda`, `276`) | "The category is Moda with 267 returns" is the same mistake as a wrong single number. If the model leaves the number out, the plain fallback is used: correct, but stiff |
| `sqlite3.Error` while reading the schema becomes `ConfigError` with the new `messages.DB_UNREADABLE` | A file that is not a database, or lacks our tables, would have crashed the CLI with a traceback |
| `build_assistant` checks the database path before it creates the Gemini client | Otherwise a mistyped path on a machine without a key is reported as a missing key. WP-06's subprocess test for a missing database would have passed here, where a `.env` exists, and failed on a grader's clone |
| The final text is scrubbed as a whole, assumptions included | The assumptions are written by the model too |
| Four strings added to `messages.py`: `RESULT_VALUE`, `RESULT_ROWS`, `DB_UNREADABLE`, `LLM_ERROR_LOG` | The package rules keep Turkish text there |

**Decisions the specification left open**

- `ask` creates the `Answer` first and the outcome functions fill it in. Every outcome goes through `_finish`, which sets all four fields, so none can keep a leftover of another.
- There is no separate counter for repairs: `trace.attempts` already holds every query tried, and its length is the bound.
- A refusal without a reason uses the model's message, or `OUT_OF_SCOPE` when there is none.
- `pipeline.py` is 283 lines, over the 200-line guideline. It is one job, and splitting it would hide the order of the steps, which is the point of the module.

**For the packages that build on this**

- **WP-06:** an LLM failure is logged as a warning with the reason (`HTTP 400: API key not valid`), so keep WARNING on stderr. The answer itself only says the model could not be reached. Set stderr to UTF-8 first.
- **WP-08:** each question sends about 7,400 input tokens to the planning model, nearly all of it the system prompt. If a per-minute token limit bites, `NL2SQL_FEWSHOT_K` is the first lever.
- **WP-08:** watch `used_fallback_answer`. If it is common for one-row results, the wording model is leaving numbers out, and the answer prompt should ask for the number.
- **WP-09, Selim:** `docs/tasarim-notu.md` still says the authorizer blocks reading the e-mail column. That is no longer the whole story (see WP-02). It was not changed here.

**Known gaps**

- The number check covers results with exactly one number. A wrong number in a list is not noticed, and neither is the right digits inside a longer number.
- A call that raised is not counted in `trace.llm_calls`, and a query that failed adds nothing to `db_seconds`.
- A very long text cell goes to the wording model in full. No column in the dev database is near a size where that matters.

**Proof**

```
python -m pytest tests/test_pipeline.py tests/test_formatting.py -q     # 82 passed
python -m pytest -q                                                     # 657 passed, 1 skipped
git status --short ecommerce_dev.db                                     # prints nothing
```

`test_the_harness_scores_the_pipeline_as_correct_when_the_sql_is_correct` runs all 26 SQL questions through the real pipeline and WP-07's scoring with a model that always writes the gold SQL: every verdict is `correct`. So a miss in WP-08 comes from the model's plan, not from the plumbing.

The tests were also checked by breaking a copy of `pipeline.py` in 16 ways (one repair too many, a blocked write repaired, rows not scrubbed, the number check off, and so on). Each one made at least one test fail.
