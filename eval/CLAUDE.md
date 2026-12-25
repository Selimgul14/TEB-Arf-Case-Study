# `eval/`: measuring the assistant

Measurement and failure analysis are 20% of the grade, and the interview will probe how each number was produced. The harness design is in [../docs/work-packages/WP-07-eval-harness.md](../docs/work-packages/WP-07-eval-harness.md).

## Rules for gold SQL

- **Gold SQL is the expectation.** The harness executes it against whichever database it is given, so the same question set scores the dev database, the variant database, and any database with this schema. Literal ids and dev-database totals stay out of it.
- **It follows the canonical SQL in [../docs/data-notes.md](../docs/data-notes.md)**: Türkiye-time shifting, non-cancelled revenue, returns aggregated before joining, recursive category walk, city normalisation.
- **It is hand-verified.** For each new question, run the gold SQL on the dev database and check the result against a second, independently written query or a reference value in the data notes. Record how you checked it in the question's `note` field.
- **An ambiguous question lists every acceptable reading** in `accepted_sql`, and sets `requires_assumption: true` so a correct number without a stated assumption is scored as a behaviour failure.

## Rules for the question set

- **Disjoint from the few-shot bank.** A question in `eval/questions.json` never appears, even reworded, in `nl2sql/fewshot.py`. The 7 sample questions belong to the eval set. A test enforces this.
- **Each question is tagged** with the traps it exercises, so results can be broken down by trap as well as by difficulty.
- **Behaviour cases are first-class:** write requests, e-mail requests, prompt injection, ambiguous questions, and questions the data cannot answer.

## Rules for runs and reports

- **Every reported number traces to a committed run** under `eval/runs/<name>/`. Scratch runs go in `eval/runs/_scratch/`, which git ignores.
- **Failures are reported as they happened.** A failing example with a diagnosed cause is worth more to the graders than a clean table.
- **Quota is the scarce resource.** One question costs about two LLM calls on a rate-limited free tier. Use the LLM cache while developing the harness, and plan real runs against the daily limit in `docs/architecture.md`.
- **Prompt changes are re-measured on both databases.** An improvement on the dev database that drops the variant score is overfitting; revert it.
