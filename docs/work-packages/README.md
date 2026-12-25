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
```

| Wave | Work packages | Runs in parallel | Needs the API key |
|---|---|---|---|
| 1 | [WP-01](WP-01-foundation.md) | no | no |
| 2 | [WP-02](WP-02-safe-execution.md), [WP-03](WP-03-gemini-client.md), [WP-04](WP-04-schema-and-prompts.md), [WP-07](WP-07-eval-harness.md), [WP-09](WP-09-design-note.md) | yes, five agents | WP-03 for its live check only |
| 3 | [WP-05](WP-05-pipeline.md) | no | no |
| 4 | [WP-06](WP-06-cli.md) | no | for one manual run |
| 5 | [WP-08](WP-08-evaluation.md) | no | **yes, and daily quota** |
| 6 | [WP-10](WP-10-readme-and-release.md) | no | for the final run |

Wave 2 is safe to run in parallel because no two of its work packages touch the same file.

## Schedule

The deadline is Monday 28 December 2026. The free tier's daily quota is the constraint that cannot be bought back, so the evaluation starts as early as possible.

| Day | Target |
|---|---|
| Friday 25 | WP-01, then wave 2. Selim creates the API key and reads his project's rate limits |
| Saturday 26 | WP-05, WP-06, first evaluation run (WP-08) |
| Sunday 27 | WP-08 iterations and report, WP-10 |
| Monday 28 | Buffer, fresh-clone check, submit |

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

## What Selim does himself

These need a person, an account, or a decision.

1. **Create a Gemini API key** at Google AI Studio on the free tier, and put it in a local `.env` as `GEMINI_API_KEY=...`. The project may ask for phone verification first.
2. **Read the project's real rate limits** at `aistudio.google.com/rate-limit` for `gemini-helium` and `gemini-3.5-flash-lite`, and write them in WP-03's hand-off notes. Google publishes no free-tier numbers, so every figure in `docs/architecture.md` is provisional until this is done.
3. **Merge each finished branch** into `main` before starting the wave that depends on it.
4. **Read each WP's hand-off notes and interview notes** as it lands. They are the raw material for the 15-minute presentation.

## Shape of a work package file

Every WP has the same sections: goal, files owned, background, specification, tests, acceptance checks, out of scope, interview notes, hand-off notes. The specification says what to build and why; where it leaves a choice open, choose the version that is easiest to explain and record the choice in the hand-off notes.
