# Architecture

How the assistant is put together and why. Each decision lists its reason and its cost, because the interview asks for both.

## Pipeline

```mermaid
flowchart TD
    Q[Turkish question] --> P["1. Plan (LLM call)"]
    P -->|clarify| C[Clarifying question]
    P -->|refuse| R[Fixed Turkish refusal]
    P -->|answer + SQL| G[2. Static guard]
    G -->|write keyword| R
    G -->|ok| X[3. Execute, read-only]
    X -->|write blocked by engine| R
    X -->|SQL error or protected column| F["4. Repair (LLM call, at most 2)"]
    F --> G
    X -->|rows| S[5. Scrub e-mails, format numbers]
    S --> A["6. Answer (LLM call), number checked against rows"]
    A --> O[Sentence + stated assumptions]
```

1. **Plan.** One LLM call receives the schema, the business rules and the question, and returns JSON: an `action` (`answer`, `clarify`, `refuse`), the SQL, and the assumptions it made.
2. **Guard.** A static check accepts a single `SELECT` or `WITH` statement.
3. **Execute.** The SQL runs on a connection that cannot write, cannot read `customers.email`, stops after a timeout and returns a capped number of rows.
4. **Repair.** A failed query goes back to the model with SQLite's error message, at most twice.
5. **Scrub and format.** E-mail patterns are masked; numbers are formatted in Python.
6. **Answer.** A second LLM call writes the Turkish sentence. For a single-number result the program checks the number appears in the sentence and falls back to a template when it does not. Assumptions are appended by the program, never left to the model.

## Outcomes

Every question ends in exactly one status. This table is the contract between the pipeline, the CLI and the eval harness.

| Status | When | `sql` | `rows` | `answer` |
|---|---|---|---|---|
| `answered` | The query ran | the executed SQL | the rows, at most `max_rows` | sentence, then assumptions, then a truncation note if rows were cut |
| `clarified` | The question is too open to answer under any default reading | `null` | `null` | the clarifying question |
| `refused` | The model declined: a write request, an e-mail request, data we do not hold, or off-topic | `null` | `null` | fixed message for write and e-mail requests; the model's explanation otherwise |
| `blocked` | The guard or the engine stopped a write | `null` | `null` | the fixed read-only message |
| `failed` | SQL still failing after the repairs, a timeout, or the LLM unreachable | the last SQL tried, or `null` | `null` | an honest failure message |

## Modules

| Module | One job | Built by |
|---|---|---|
| `nl2sql/types.py`, `errors.py` | Data contracts and exceptions every boundary uses | WP-01 |
| `nl2sql/config.py` | `Settings`, read from environment variables | WP-01 |
| `nl2sql/messages.py` | Every fixed Turkish string | WP-01 |
| `nl2sql/turkish.py` | Turkish text folding, as a SQLite expression and as a Python function, from one list of character pairs | WP-01 |
| `nl2sql/guard.py` | Static SQL check | WP-02 |
| `nl2sql/executor.py` | `Database`: read-only connection, authorizer, timeout, row cap | WP-02 |
| `nl2sql/pii.py` | E-mail masking | WP-02 |
| `nl2sql/llm.py` | `GeminiClient`: JSON output, throttle, retry, model fallback, token counts, optional disk cache | WP-03 |
| `nl2sql/schema.py` | Reads the schema and value hints from the database at run time | WP-04 |
| `nl2sql/schema_select.py` | Chooses the tables one question needs, without a model call. Used only when `NL2SQL_SCHEMA_MODE=selected` | WP-12, optional |
| `nl2sql/prompts.py` | The plan, repair and answer prompts | WP-04 |
| `nl2sql/fewshot.py` | Example question–SQL pairs and their selection | WP-04 |
| `nl2sql/formatting.py` | Turkish number formatting, result table text, fallback answer, number check | WP-05 |
| `nl2sql/pipeline.py` | `Assistant.ask`: the steps above, in order | WP-05 |
| `ask.py` | The CLI the brief mandates, plus a chat mode | WP-06 |
| `web.py`, `web_static/` | The same assistant as a page in the browser, on this machine only | WP-11 |
| `eval/` | Question set with gold SQL, comparison, runner, variant database | WP-07 |

Import direction and coding conventions are in [`nl2sql/CLAUDE.md`](../nl2sql/CLAUDE.md).

## Safety layers

Verified on the dev database; the evidence table is in [WP-02](work-packages/WP-02-safe-execution.md).

| Layer | Mechanism | Stops |
|---|---|---|
| 0 | Prompt instruction | Most requests before any SQL exists. Counts for nothing on its own |
| 1 | Static guard | Non-`SELECT` text, with a precise reason for the user |
| 2 | `mode=ro` connection and `PRAGMA query_only` | Writes to the database file, at the OS level |
| 3 | SQLite authorizer allow-list, plus a text check for joins that match on the e-mail column | Every non-read action and every read of `customers.email` that SQLite reports, decided by its own parser. SQLite does not report a column that a join matches by name (`USING (email)`, `NATURAL JOIN`), so `Database.run` refuses those joins itself |
| 4 | Progress-handler deadline, `fetchmany` cap, 1 MB cell limit | Long queries, huge results, memory blow-ups |
| 5 | E-mail regex on rows and on the final text | An address composed by the model or stored in free text |

## Decisions

| # | Decision | Why | Cost |
|---|---|---|---|
| D1 | Plain Python, standard-library `sqlite3`, one LLM SDK. No agent framework, no SQL parser library | Selim must explain every line; a framework hides the control flow the interview is about | We write the retry loop and the JSON handling ourselves |
| D2 | Two LLM calls per question: plan, then answer | The SQL must be validated and executed between them; the answer needs the rows | Twice the quota of a one-call design |
| D3 | The plan is structured JSON with an `action` enum | Clarifying and refusing become ordinary branches the program can test, in place of text to be parsed | The model must fit a schema; a malformed reply is a failure |
| D4 | The authorizer is the security boundary; the static guard is a courtesy filter | A text filter can disagree with the database about what a string means. The authorizer is the database's own parser | The guard duplicates some of what the engine would reject anyway |
| D5 | `customers.email` is denied in the authorizer, with `DENY` over `IGNORE`; joins that match on it by name are refused by a text check; and the column is left out of the schema shown to the model | Meets "technically enforced" for the personal-data rule. `IGNORE` would silently return NULLs and wrong counts. The authorizer alone was not enough: `customers a FULL JOIN customers b USING (email)` returned real addresses until WP-02 closed it | `SELECT *` on `customers` and every `NATURAL JOIN` fail and need a repair round |
| D6 | Emitted SQL is plain SQLite on the base tables: no registered functions, no helper views | The `sql` field in `results.json` stays runnable by a grader on a stock SQLite | The city normalisation is a 12-deep `replace(...)` the model must copy exactly |
| D7 | Assumption-first ambiguity policy: answer under a documented default reading and state it; ask only when no default reading exists | The brief accepts either. Batch mode cannot hold a conversation, so a clarifying question there forfeits the answer | Some answers follow a reading the user did not mean; the stated assumption is what makes that visible |
| D8 | Assumptions are appended to the answer by the program | "State the assumption explicitly" is graded; a model may drop it from its prose | The answer reads slightly mechanical |
| D9 | Schema and value hints (statuses, coupon codes, category tree, city spellings, date range) are read from the database at run time | The hidden database has different values; a prompt with dev values baked in would mislead | A few extra queries at start-up |
| D10 | Output shape mirrors `sample_questions.json`: one cell for a count, money rounded to 2 decimals, months as `YYYY-MM`, label column before metric column | The graders compare rows; matching their conventions removes format mismatches | Less freedom to add helpful extra columns |
| D11 | Repairs are bounded at 2. A blocked write is never repaired; a protected-column error is | Bounded as the brief requires. Asking the model to "fix" a `DELETE` would be asking it to try harder to write | A third attempt might occasionally have succeeded |
| D12 | Row cap 500 through `fetchmany`; timeout 5 s through the progress handler | No SQL rewriting, no threads. 500 covers every list a business user reads while stopping a full-table dump | A legitimate 501-row list is cut, with a note saying so |
| D13 | Numbers are formatted by Python, and a single-number answer is checked against the rows | A model can transpose digits when copying a number into a sentence | Lists are not checked the same way |
| D14 | `gemini-3.5-flash-lite` plans the SQL and words the answer. Each step has its own setting, and planning can fall back to a second model when quota is exhausted | The first plan was a stronger planner, `gemini-helium`. Its free tier turned out to allow 20 requests a day, so a hidden test of more than 20 questions would change models halfway. In the final runs the lighter model got the right rows for all 28 SQL questions on both databases, and 55 of the 56 answers passed (`dev-final`, `variant-final`) | On 11 hard questions both models planned everything correctly (`variant-helium` against `variant-final`), with `gemini-helium` about 20 times slower. Eleven questions cannot rule out a difference on harder ones. With one model for everything the fallback does nothing until `NL2SQL_MODEL` names another |
| D15 | Throttle between calls, bounded exponential backoff on 429 and 5xx | Free-tier limits are per minute and per day; a batch must survive both | Batch runs are slow by design |
| D16 | Optional on-disk LLM cache, off by default | Daily quota is the scarcest resource while developing | A cached reply hides model variance; real eval runs record whether the cache was on |
| D17 | Gold SQL is executed live, on whichever database the harness is given | The same question set scores the dev database, the variant, and the graders' | Gold SQL must itself be correct; each query is hand-verified |
| D18 | A generated variant database with planted edge cases | The only way to notice overfitting to the dev data before the hidden test does | An hour of generator code |
| D19 | `results.json` carries exactly the five keys in the brief; diagnostics go to a separate file on request | An automated grader may validate the shape | Latency and cost are not visible in the main output |
| D20 | The whole schema is sent for every question. Per-question table selection is an optional switch, built and measured in WP-12, and off by default | The six table sections are 9% of the planning prompt, so selection saves little and adds a way to drop a needed table. The hidden test is worth more than the tokens. The design note covers 200 tables, where selection becomes necessary | The bonus item is delivered as a measurement, not as the default behaviour |
| D21 | Prompts are written in English with a Turkish glossary and Turkish examples; all output text is Turkish | Instructions are followed most reliably in English, while the glossary pins the business terms users actually type | Two languages in one prompt |
| D22 | README, evaluation report and design note are in Turkish; code and comments in English | The brief and the graders are Turkish; English code is the working norm | None worth noting |
| D23 | The web interface is a second front door to `Assistant`, served by the standard library's `http.server`. No framework, no new dependency, and no ability the command line lacks: it takes a question, never SQL | D1 again: one screen does not justify a framework and its execution model, and the page runs after the same three-package install | Server and page code that a UI framework would hide, and a plain look |
| D24 | The web server builds one `Assistant` per request, lets one question run at a time, and keeps no conversation | A SQLite connection cannot change threads; the free tier rules out parallel calls; a server without sessions has nothing to expire | A second browser tab waits, and a pending clarification lives in the page |
| D25 | The page has its own safety measures, apart from the SQL layers: the server listens on `127.0.0.1` only, checks the `Host` header, accepts only JSON, and serves three fixed files; the page writes every value with `textContent` under a content security policy | A browser adds risks the command line does not have: data shown as HTML, another site posting to the local server, another site reading answers through a re-pointed domain name | The page cannot be opened from another machine |
| D26 | The page is a conventional chat thread: the question on the right, the reply on the left, the composer at the bottom, system fonts and no image files. Its look and states are in `docs/web-design-brief.md` | Selim chose the layout people already know, from three sketches of the same screen, so that nobody has to learn the page | A chat suggests a memory the assistant does not have. The page says so under the composer, in the clarification notice, and in the line that names the question a reply answers |

## Ambiguity policy

The default readings below are documented assumptions. The prompt lists them, the model names the one it used in `assumptions`, and the program appends it to the answer.

| Question pattern | Default reading |
|---|---|
| "Kaç sipariş verildi" | All orders placed, cancelled included |
| A month with no year | That month in the year the data covers |
| "Geçen ay", "bu yıl", "son 30 gün" | Relative to the latest order date in the database |
| "En çok satan" | By units sold |
| "En iyi müşteri", "en değerli müşteri" | By revenue |
| "Kategori" with no qualifier | Top-level category, subcategories rolled up |
| Customer rankings and lists | Current customers only (`is_deleted = 0`) |
| Net revenue for a period | Refunds follow their order's date |
| "Kaç ürün var" with no qualifier | All products, active and inactive together |
| "İade oranı" | Returned order lines divided by order lines of non-cancelled orders |

The model asks a clarifying question only when no default applies and the readings differ materially, for example "Satışlar nasıl?" or "En iyisi hangisi?".

A question the data cannot answer (profit, stock, staff) is refused as `not_in_data` with an explanation of what is missing. Inventing a proxy would be a silent guess.

## The LLM: Gemini API free tier

Read from Google's documentation on 2026-12-25. Nothing here was run against the live API, so WP-03 starts with a live smoke check.

| Fact | Detail |
|---|---|
| SDK | `google-genai` 3.12.0, requires **Python 3.11 or newer** |
| Call | `client.models.generate_content(...)`. The docs now label it legacy and fully supported; it is one stateless call, which is all this design needs |
| JSON output | `response_mime_type="application/json"` with `response_json_schema=<JSON Schema dict>`. Enums are supported, nullable is `{"type": ["string", "null"]}`, and keys come back in schema order |
| Temperature | Deprecated and silently ignored on every current model. We send none. Runs are therefore not repeatable, and the evaluation report says so |
| Thinking | Set with `thinking_level`. It cannot be switched off on Gemini 4 models. Thinking tokens are billed as output |
| Token counts | `response.usage_metadata`: `prompt_token_count`, `candidates_token_count`, `thoughts_token_count`, `total_token_count` |
| Errors | `google.genai.errors.APIError` with `.code`; `ClientError` for 4xx including 429, `ServerError` for 5xx |
| API key | The SDK reads `GEMINI_API_KEY` or `GOOGLE_API_KEY`, and `GOOGLE_API_KEY` wins when both are set. We read `GEMINI_API_KEY` ourselves and pass it explicitly |

**Models available free of charge**

| Model | Class | Paid price per 1M tokens (input / output) | Free-tier limits |
|---|---|---|---|
| `gemini-helium` | Flash-class, Gemini 4, released 2026-12-18 | $1.50 / $7.50 | **20 requests/day**, read from the API's own 429 on 2026-12-25 |
| `gemini-3.5-flash-lite` | Flash-Lite | $0.30 / $2.50 | Unofficial reading, October 2026: 15 requests/minute, 500 requests/day |
| `gemini-3.8-flash` | Previous Flash | $0.75 / $3.75 | Unofficial reading: 5 requests/minute, **20 requests/day** |

Google does not publish free-tier limits for text models; each project's limits are shown at `aistudio.google.com/rate-limit`. They apply per project, and the daily quota resets at midnight Pacific time. **Selim reads the real numbers for his project there and records them in WP-03's hand-off notes before the first evaluation run.**

**Configuration:** `gemini-3.5-flash-lite` plans and answers. The project started with `gemini-helium` as the planner and changed in WP-08 (D14). `gemini-helium` and `gemini-3.8-flash` are ruled out as defaults for the same reason: 20 requests a day do not cover one evaluation run.

**Quota arithmetic:** one question costs about 2 calls, one to plan and one to word the answer, plus up to 2 repair calls. Both use the same model and so the same quota. A 40-question evaluation run is about 40 planning calls and 28 answer calls.

**Data-use risk:** on the free tier Google may use prompts and responses to improve its products, human reviewers may read them, and the terms say not to submit personal information. E-mail addresses never reach the model, because the engine refuses to read them. Customer names in result rows do. The data here is fictional, so the risk is accepted for the case study, stated under known gaps in the README, and addressed in the design note (paid tier or a self-hosted model, plus replacing names with placeholders before the answer call).

## Configuration

All settings come from environment variables, with a local `.env` loaded by `ask.py` for convenience.

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | none, required | API key |
| `NL2SQL_MODEL` | `gemini-3.5-flash-lite` | Model for the plan and repair calls |
| `NL2SQL_ANSWER_MODEL` | `gemini-3.5-flash-lite` | Model for the answer call |
| `NL2SQL_FALLBACK_MODEL` | `gemini-3.5-flash-lite` | Used for planning once the main model's quota is exhausted; no effect when it is the main model; empty disables it |
| `NL2SQL_THINKING_LEVEL` | `low` | Thinking level for plan and repair calls; empty sends none |
| `NL2SQL_MIN_CALL_INTERVAL_S` | `4.0` | Minimum seconds between two calls to the same model |
| `NL2SQL_LLM_MAX_RETRIES` | `4` | Retries on 429 and 5xx |
| `NL2SQL_LLM_TIMEOUT_S` | `90` | Per-request timeout |
| `NL2SQL_MAX_ROWS` | `500` | Row cap |
| `NL2SQL_QUERY_TIMEOUT_S` | `5` | Query timeout |
| `NL2SQL_MAX_REPAIRS` | `2` | Repair attempts after the first query |
| `NL2SQL_ANSWER_ROWS` | `50` | Rows shown to the answer model |
| `NL2SQL_FEWSHOT_K` | `0` | Number of examples selected per question; 0 sends the whole bank, a negative value sends none. Measured in WP-08: whole bank 28/28, 4 examples 28/28, none 25/28 |
| `NL2SQL_LLM_CACHE_DIR` | empty | Directory for the on-disk reply cache; empty disables it |
