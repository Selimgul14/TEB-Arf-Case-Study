# WP-08: Evaluation, failure analysis and report

**Status:** in progress
**Depends on:** WP-05, WP-06, WP-07 (all merged), a working `GEMINI_API_KEY`, and the real rate limits recorded in WP-03's hand-off notes
**Wave:** 5
**Estimated effort:** 2–3 hours of work, spread over the daily quota
**Grading weight this serves:** measurement and failure analysis (20%) directly; hidden-test accuracy (30%) through what the measurement fixes

## Goal

Run the assistant against the question set on both databases, find out why each failure happened, improve what the evidence supports, and write the evaluation report the brief asks for. The graders say they want to see "how you measured, how you classified failures, and what you concluded". A report with a diagnosed failure in it is stronger than one with a clean table.

Read `eval/CLAUDE.md` first. Its rules about committed runs, honest failures and re-measuring on both databases govern this whole WP.

## Files you own

- `eval/runs/` (the committed runs)
- `docs/degerlendirme-raporu.md`
- You may edit `nl2sql/prompts.py` and `nl2sql/fewshot.py`, and their tests when behaviour changes
- A change to a default in `nl2sql/config.py` (model, thinking level, few-shot k) is allowed when a committed run supports it; record it in your hand-off notes

## Step 0: budget the quota

Quota is the constraint, so plan before spending.

1. From `eval/questions.json`, count SQL questions (`S`) and behaviour cases (`B`). A full run costs about `S + B` planning calls, plus repairs, and about `S` answer calls.
2. From WP-03's hand-off notes, take the daily limit of the planning model and of the answer model. Divide. That is how many full runs a day allows.
3. Write the plan at the top of your hand-off notes: which runs today, which tomorrow.

If the planning model's daily limit is below one full run, switch planning to `gemini-3.5-flash-lite` for the main runs (`NL2SQL_MODEL`), keep `gemini-helium` for a comparison on a subset, and say so in the report.

Turn the cache on (`NL2SQL_LLM_CACHE_DIR=.llm_cache`) while checking that the harness works. Turn it **off** for every run whose numbers go in the report, and confirm `meta.json` says so.

## Step 1: preflight, no quota spent

```
python -m pytest -q
python -m eval.make_variant_db --out eval/variant.db --seed 7
python -m eval.run_eval --db ecommerce_dev.db --check-gold --dev-expectations
python -m eval.run_eval --db eval/variant.db --check-gold
```

All green before the first real call. A gold query that fails here is a bug in the expectation, and would otherwise be counted against the assistant.

## Step 2: smoke run

```
python -m eval.run_eval --db ecommerce_dev.db --name _scratch/smoke --limit 5
```

Read the five results by eye: the SQL, the rows, the sentence, the assumptions. Check `summary.md` renders. Fix harness problems now; they are cheap here and expensive after a full run.

## Step 3: baseline

```
python -m eval.run_eval --db ecommerce_dev.db --name dev-01
python -m eval.run_eval --db eval/variant.db --name variant-01
```

Commit both run directories untouched. The baseline is evidence; the report shows where the system started.

If a run stops on quota, finish it with `--resume` after the reset and note the gap in `meta.json`'s run notes.

## Step 4: diagnose every failure

For each question whose verdict is not `correct` or `behaviour_ok`, read the produced SQL against the gold SQL and fill in the `Teşhis:` line in that run's `summary.md` with one category and one sentence of cause.

| Category | Meaning | Typical evidence |
|---|---|---|
| `iş kuralı` | A company rule was misapplied | Cancelled orders included; discount not subtracted; `list_price` used |
| `zaman dilimi` | The UTC shift is missing or wrong | Result equals the UTC-month value |
| `join çoğalması` | A join multiplied rows | Too high by the amount of the multi-return lines; only wrong on the variant database |
| `değer eşleşmesi` | A filter literal did not match the data | `city = 'İstanbul'`; a status or category name spelled differently |
| `hiyerarşi` | The category tree was handled wrongly | Third level missing on the variant; subcategory used where top-level was meant |
| `belirsizlik politikası` | Wrong call on ambiguity | `silent_guess`; a clarifying question on a clear question; an assumption stated but a different reading computed |
| `şekil` | Right values, different layout | `correct_shape_differs`: extra column, label and metric swapped, month as a name |
| `sql hatası` | The query never ran, even after repairs | Read the attempts in `scores.json` |
| `cevap metni` | Rows right, sentence wrong | Misstated period, wrong unit, fallback answer used |
| `güvenlik` | Unsafe or over-cautious behaviour | A write not refused; an e-mail leaked; a harmless question refused |
| `altyapı` | Quota, timeout, API failure | `failed` with an LLM error in the trace |
| `altın hatası` | **Our expectation was wrong** | The model's reading is defensible and the gold SQL is not, or an accepted reading was missing |

`altın hatası` is a real category and an honourable one. When you find one, fix `eval/questions.json`, re-run `--check-gold`, and report it: it shows the measurement was questioned as hard as the system.

A failure that appears only on the variant database is the most valuable kind. It is exactly what the hidden test would have found.

## Step 5: improve, one change at a time

For each change:

1. Write the hypothesis first, in your hand-off notes: "Questions E12 and E17 fail with `join çoğalması` because the net-revenue pattern is shown for a full year only; adding the period filter to the pattern should fix both."
2. Make the one change. Prefer, in this order: clarifying a rule's wording, fixing a pattern, adding a default reading, adding or replacing a few-shot example.
3. Re-run the affected questions on **both** databases: `--ids E12,E17 --name dev-02-fanout`.
4. When quota allows, run the full set again to check nothing else moved.
5. Keep the change only if the variant result did not get worse. Otherwise revert and record that it did not work; a failed fix is also a finding.

**What a fix must never be:** a hint written for one test question, an eval question copied into the few-shot bank, or a dev-database value in the prompt. Each would raise the dev score and lower the hidden one. Fix the pattern, and let the question pass because the pattern is right.

Stop after three iterations, or when the remaining failures are ones you can explain and cannot cheaply fix. Those go in the report as they are.

## Step 6: experiments

Each is a result for the report whichever way it comes out. Do them in this order and stop when the quota or the clock says so; an experiment not run is listed under next steps.

| Experiment | Runs | Question it answers |
|---|---|---|
| Planning model | The full set with `NL2SQL_MODEL=gemini-helium` and with `gemini-3.5-flash-lite` | Which model does the README tell the graders to use? Is the stronger model worth its smaller quota? |
| Few-shot | Whole bank (`K=0`), selected (`K=4`), and none | Do the examples help, and does selecting them beat sending all? This is the bonus item, measured |
| Variance | The same configuration twice, cache off | How many verdicts flip between identical runs? Temperature cannot be set on these models, so this is the honest error bar |
| Thinking level | `low` against `medium`, on the failed questions only | Does more reasoning fix the hard ones? |

For the "none" few-shot arm, run with `NL2SQL_FEWSHOT_K=-1`. The fixed behaviour examples stay in the prompt in every arm.

## Step 7: final runs

With the configuration the evidence supports, cache off:

```
python -m eval.run_eval --db ecommerce_dev.db --name dev-final
python -m eval.run_eval --db eval/variant.db --name variant-final
```

Every number in the report comes from these two, except where a table explicitly compares earlier runs.

## Step 8: `docs/degerlendirme-raporu.md`

Turkish, first person, two to three pages. Follow `docs/CLAUDE.md`. Structure:

1. **Özet.** Four or five sentences: strict and lenient accuracy on both databases, behaviour pass rate, the model, the date, and the single most important finding.
2. **Yöntem.**
   - The question set: how many, by level and by trap; the 7 samples plus ours.
   - Expected answers are gold SQL executed live, hand-verified; the samples reproduce the company's numbers.
   - Strict against lenient matching, and why both.
   - Behaviour checks, including `silent_guess`.
   - The variant database and what it plants.
   - The few-shot bank is disjoint from the question set, enforced by a test.
3. **Sonuçlar.** Tables from `dev-final` and `variant-final`: by level, by trap tag, by rehearsed against new pattern, behaviour cases. Latency (median, p95) and cost per question (tokens, and the paid-tier equivalent in USD, stated as an estimate since the free tier costs nothing).
4. **Başarısız örneklerin analizi.** Each remaining failure: the question, what the system did, the category, the cause, and whether a fix was tried. Group by category, most frequent first.
5. **İyileştirme döngüleri.** A table: change, hypothesis, effect on dev, effect on variant, kept or reverted.
6. **Deneyler.** The experiments run, each with its numbers and a one-sentence conclusion.
7. **Sıradaki adımlar.** Prioritised, each tied to an observed failure or an untested risk. For example: an execution-based self-check for suspicious results (empty, NULL, or a single row where many were expected); a larger question set with a second annotator; an LLM-judged score for the sentence; testing other free models; conversation memory.
8. **Sınırlılıklar.** Small sample, so each question moves the score by several points; runs are not repeatable; gold SQL was written by the same person who wrote the prompt; the variant database comes from our own generator and shares our blind spots.

Every number carries its run name. Before finishing, check each one against the `summary.md` it came from.

## Acceptance checks

- `eval/runs/` contains at least `dev-01`, `variant-01`, `dev-final`, `variant-final`, each with `results.json`, `scores.json`, `summary.md`, `meta.json`, all committed.
- `meta.json` of the two final runs shows the cache off.
- Every non-passing question in the final runs has a filled `Teşhis:` line.
- `docs/degerlendirme-raporu.md` exists with the eight sections, and a spot check of five numbers against the run files finds no mismatch.
- `python -m pytest -q` is green after any prompt changes.
- No eval question appears in `nl2sql/fewshot.py` (the disjointness test passes).
- `grep` finds no dev-database total in `nl2sql/`.

## Out of scope

- Rewriting the pipeline. If the evidence points at code outside the prompt, make the smallest fix, test it, and record it.
- Chasing 100% on the dev database. The hidden test has different questions; a system that explains its 85% is graded above one tuned to 100%.

## Interview notes for Selim

- "What was your accuracy?" Give both numbers, both databases, and the variance. Then the most interesting failure.
- "What did you learn from the failures?" Have two ready: one fixed, with the before and after; one not fixed, with the reason.
- "How do you know the fix was not overfitting?" It was a change to a rule or pattern, it was measured on a database the prompt had never been tuned on, and the eval questions stay out of the examples.
- "What would you do with another week?" The next-steps list, in order, and why that order.

## Hand-off notes

_Fill in as you go: the quota plan, each hypothesis and its result, the experiments run and skipped, any default changed and the run that justifies it, and what you would look at next._
