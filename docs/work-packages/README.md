# Work packages

The build plan. Each work package (WP) is sized for one agent in one session, owns its own files, and ends with checks that anyone can run.

## How to take a work package

1. Read [`../../CLAUDE.md`](../../CLAUDE.md), [`../brief.md`](../brief.md) and your WP file in full. Read [`../architecture.md`](../architecture.md) and [`../data-notes.md`](../data-notes.md) when your WP says to.
2. Confirm every WP under **Depends on** is merged into `main`. If one is missing, stop and tell Selim; building against code that is not there produces work that does not fit.
3. Branch `wp/NN-short-name` from `main`, set your WP's `Status` line to `in progress`, and build.
4. Finish when every acceptance check passes. Fill in **Hand-off notes**, set `Status` to `done`, commit.

## Order

```mermaid
flowchart LR
    WP01[WP-01 Foundation] --> WP02[WP-02 Safe execution]
    WP01 --> WP03[WP-03 Gemini client]
    WP01 --> WP04[WP-04 Schema and prompts]
    WP01 --> WP07[WP-07 Eval harness]
    WP01 --> WP09[WP-09 Design note]
    WP02 --> WP05[WP-05 Pipeline]
    WP03 --> WP05
    WP04 --> WP05
    WP05 --> WP06[WP-06 CLI]
    WP06 --> WP08[WP-08 Evaluation and report]
    WP07 --> WP08
    WP08 --> WP10[WP-10 README and release check]
    WP09 --> WP10
    WP06 --> WP11[WP-11 Web interface]
    WP11 --> WP10
    WP08 --> WP12[WP-12 Schema selection]
    WP12 -. optional .-> WP10
```

| Wave | Work packages | Runs in parallel | Needs the API key |
|---|---|---|---|
| 1 | [WP-01](WP-01-foundation.md) | no | no |
| 2 | [WP-02](WP-02-safe-execution.md), [WP-03](WP-03-gemini-client.md), [WP-04](WP-04-schema-and-prompts.md), [WP-07](WP-07-eval-harness.md), [WP-09](WP-09-design-note.md) | yes, five agents | WP-03 for its live check only |
| 3 | [WP-05](WP-05-pipeline.md) | no | no |
| 4 | [WP-06](WP-06-cli.md) | no | for one manual run |
| 5 | [WP-08](WP-08-evaluation.md), [WP-11](WP-11-web-interface.md) | yes, two agents | WP-08: **yes, and daily quota**. WP-11: a few calls for its browser check, with the cache on |
| 6 | [WP-12](WP-12-schema-selection.md), optional | no | about 130 calls for its live runs |
| 7 | [WP-10](WP-10-readme-and-release.md) | no | for the final run |

Wave 2 is safe to run in parallel because no two of its work packages touch the same file. WP-11 is safe beside WP-08 because it changes no prompt and no evaluation file; the one file both touch is `nl2sql/messages.py`, in different places.

## Bonus items

The brief lists five, and says a bonus item never makes up for a missing mandatory one. WP-01 to WP-10 are the mandatory path and come first. WP-11 and WP-12 are the bonus packages.

| Bonus item in the brief | State | Built in | What the README can point to |
|---|---|---|---|
| Only the relevant tables' schema in the prompt | To build, as a switch that stays off by default | WP-12 | The table-recall files and the `*-select` runs |
| Similar question–SQL examples chosen per question | Built: `select_examples`, switched by `NL2SQL_FEWSHOT_K`. The default sends the whole bank | WP-04 | The few-shot experiment in WP-08, step 6 |
| Latency and estimated cost per question | Built: every answer's `Trace`, `ask.py --trace`, and the tables in each run's `summary.md` | WP-05, WP-06, WP-07 | The final runs, and the cost line under each answer in the web page |
| A simple web UI or a chat-style CLI | The chat CLI is built (`ask.py --chat`). Selim wants a web page as the interface | WP-06, WP-11 | The page and its screenshot |
| Tests, especially for the safety layer | Built | WP-02, and every package since | The test count, and `tests/test_guard.py`, `test_executor.py`, `test_pii.py` |

## Schedule

The deadline is Monday 28 December 2026. The free tier's daily quota is the constraint that cannot be bought back, so the evaluation comes before everything that can wait.

| Day | Target |
|---|---|
| Friday 25 | Done: WP-01 to WP-07 and WP-09 are merged, and WP-08 has its baselines |
| Saturday 26 | WP-08 final runs and report. WP-11 beside it |
| Sunday 27 | WP-12 if the quota and the day allow, then WP-10 |
| Monday 28 | Buffer, fresh-clone check, submit |

The bonus packages give way first. If Sunday runs short, WP-12 is dropped and WP-10 reports that bonus item as not built.

## File ownership

| WP | Owns |
|---|---|
| 01 | `requirements.txt`, `.env.example`, `pytest.ini`, `nl2sql/__init__.py`, `nl2sql/types.py`, `nl2sql/errors.py`, `nl2sql/config.py`, `nl2sql/messages.py`, `nl2sql/turkish.py`, stub versions of every other module, `tests/conftest.py`, `tests/fakes.py`, `tests/test_contracts.py` |
| 02 | `nl2sql/guard.py`, `nl2sql/executor.py`, `nl2sql/pii.py`, `tests/test_guard.py`, `tests/test_executor.py`, `tests/test_pii.py` |
| 03 | `nl2sql/llm.py`, `tests/test_llm.py` |
| 04 | `nl2sql/schema.py`, `nl2sql/prompts.py`, `nl2sql/fewshot.py`, `tests/test_schema.py`, `tests/test_prompts.py`, `tests/test_fewshot.py` |
| 05 | `nl2sql/pipeline.py`, `nl2sql/formatting.py`, `tests/test_pipeline.py`, `tests/test_formatting.py` |
| 06 | `ask.py`, `tests/test_cli.py` |
| 07 | `eval/__init__.py`, `eval/questions.json`, `eval/compare.py`, `eval/run_eval.py`, `eval/make_variant_db.py`, `tests/test_compare.py`, `tests/test_eval_questions.py`, `tests/test_variant_db.py` |
| 08 | `eval/runs/`, `docs/degerlendirme-raporu.md`; may edit `nl2sql/prompts.py` and `nl2sql/fewshot.py` |
| 09 | `docs/tasarim-notu.md` |
| 10 | `README.md`; small fixes anywhere, each listed in its hand-off notes |
| 11 | `web.py`, `web_static/`, `tests/test_web.py`; adds a block to `nl2sql/messages.py` and a line to the root `CLAUDE.md`; deletes `WP-11-page-reference.html` when the page is built |
| 12 | `nl2sql/schema_select.py`, `eval/table_recall.py`, `eval/fresh_questions.json`, `tests/test_schema_select.py`, `tests/test_table_recall.py`, the `table-recall` and `*-select` directories under `eval/runs/`; small edits to `nl2sql/schema.py`, `nl2sql/config.py` and `nl2sql/pipeline.py`; one subsection of `docs/degerlendirme-raporu.md` |

## What Selim does himself

These need a person, an account, or a decision.

1. **Create a Gemini API key** at Google AI Studio on the free tier, and put it in a local `.env` as `GEMINI_API_KEY=...`. The project may ask for phone verification first.
2. **Read the project's real rate limits** at `aistudio.google.com/rate-limit` for `gemini-helium` and `gemini-3.5-flash-lite`, and write them in WP-03's hand-off notes. Google publishes no free-tier numbers, so every figure in `docs/architecture.md` is provisional until this is done.
3. **Merge each finished branch** into `main` before starting the wave that depends on it.
4. **Read each WP's hand-off notes and interview notes** as it lands. They are the raw material for the 15-minute presentation.
5. **Open the web page once** when WP-11 lands, if its agent had no browser: the checks by hand in its file take a few minutes, and they are the only test of the page's JavaScript.
6. **Decide whether WP-12 runs.** It is optional, it needs WP-08 finished, and its live runs cost about 130 model calls. Its file opens with the numbers to decide on.

## Shape of a work package file

Every WP has the same sections: goal, files owned, background, specification, tests, acceptance checks, out of scope, interview notes, hand-off notes. The specification says what to build and why; where it leaves a choice open, choose the version that is easiest to explain and record the choice in the hand-off notes.
