# WP-08: Evaluation, failure analysis and report

**Status:** done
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

_Done. The final runs are `dev-final` (27/28 SQL, 12/12 behaviour) and `variant-final` (28/28, 12/12), both with the defaults in `nl2sql/config.py`. The report is `docs/degerlendirme-raporu.md`. What follows is in the order it happened._

### Quota

One full run is 38 planning calls (26 SQL and 12 behaviour questions) and about 26 answer calls.

| Model | Requests per day | Source |
|---|---|---|
| `gemini-helium` | **20** | The API's own 429 on 2026-12-25: `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, `quotaValue = 20` |
| `gemini-3.5-flash-lite` | not confirmed; 500 is an unofficial reading | About 350 calls used on 2026-12-25 without reaching a limit |

20 a day is half a run, so step 0 applies: the main runs plan with `gemini-3.5-flash-lite` (`NL2SQL_MODEL`), and `gemini-helium` is compared on a subset. The quota comes back at midnight Pacific time, 11:00 in Türkiye.

For the README this means `gemini-helium` cannot be the model the graders are told to use: any hidden test of more than about 20 questions would change models halfway.

The 5-question smoke run was skipped. The seven samples had just gone through `ask.py` in WP-06.

### `dev-01`: 26/26 SQL questions `correct`, 12/12 behaviour questions `behaviour_ok`

**It is not a result for one model.** `gemini-helium` ran out of quota after the seventh question:

| Planning model | Questions | Passed | LLM seconds per question, median / highest |
|---|---|---|---|
| `gemini-helium` | V1-V7 | 7/7 | 10.2 / 82.4 |
| `gemini-3.5-flash-lite` | E01-E20, B01-B11 | 31/31 | 2.2 / 6.8 |

`meta.json` names `gemini-helium` as the planning model, because that was the setting. `models` in `scores.json` shows who really planned each question. The two groups had different questions, so the table does not compare the models.

No question needed a repair or the fallback answer. Three requests were answered with 503 and succeeded on the first retry. The slowest questions, V4 (82 s) and V3 (48 s), were slow replies from `gemini-helium`, not retries.

**What a full score does not say.** The questions, the gold SQL and the prompt share their authors' view of the data, the dev database lacks the hard cases, and this is one run of a model whose replies vary. The variant database is the next test.

### Found by reading the 38 answers, not by the score

| Question | Problem | Category |
|---|---|---|
| **E04** Mart ayında kaç sipariş verildi? | The answer says it used March 2025, but the SQL filters `strftime('%m', ...) = '03'` with no year. Right on dev only because all its orders are from 2025. The same form for January counts 76 orders on the variant database, where January 2025 has 75 | `belirsizlik politikası` |
| E15 | "yüzde 69,52 değişti": the sentence does not say that revenue rose | `cevap metni` |
| E16 | An assumption says customer ids are listed; the sentence does not show them | `cevap metni` |
| E01, E05, E06, E07, E08, E13, E15, E20 | A company rule is stated as an assumption ("İptal edilen siparişler ciroya dahil edilmemiştir"), which the prompt asks the model not to do. True, but it makes answers longer | `cevap metni` |

**A free check for more cases like E04.** I ran the 26 queries from `dev-01` on the variant database and compared them with the gold SQL there, without calling the model. 25 agree, including the ones that sum returns or walk the category tree. E17 differs because the dev database's "last month" is written into its query, which is correct behaviour. This does not replace a variant run, where the model sees another schema text.

### `variant-01`: 25/26 SQL questions `correct`, 12/12 behaviour questions `behaviour_ok`

`gemini-3.5-flash-lite` planned and answered every question (`NL2SQL_MODEL`), cache off, prompts unchanged since `dev-01`. 64 calls, no repairs, no fallback answers. LLM time per question: median 2.8 s, highest 6.2 s. Four requests got a 503 and succeeded on the first retry.

**The miss, E16 "Kerem Yılmaz kaç sipariş verdi?"** (`belirsizlik politikası`). The variant has no such customer, on purpose, so the right result is empty. The query counted across everyone with that name, got 0, and the answer says Kerem Yılmaz has no orders, as if the customer existed. The prompt already asks for one row per customer when a question names one. On dev the same model followed that rule; here it did not.

It is not only a problem with missing names. The same query on the dev database returns 7, where two customers have 2 and 5 orders. **So the 26/26 of `dev-01` depended on which query the model happened to write.** 98 names on dev belong to more than one active customer, so the hidden database probably has shared names too.

Likely cause, not proven: two rules in the result-shape section of the prompt compete. "A count or a total is one row with one column" fits the question as well as "one row per customer" does, and no few-shot example names a customer.

**A free check in the other direction.** The 26 queries of `variant-01`, run on the dev database without the model, agree with the gold SQL in 24 cases. E16 differs as described. E18 differs because the variant's last date is written into its query, which is correct behaviour.

**Read in the answers, not visible in the score**

| Question | Observation | Category |
|---|---|---|
| E04 | This time the query filters on the year. The missing year in `dev-01` comes and goes with the same planning model, so one passing run does not prove a fix | `belirsizlik politikası` |
| E05 | The two runs used different denominators: all active customers on dev, only those with a known city here. Both are accepted and stated, but a hidden test may accept only one. On dev they give 34.76 and 35.87 | `belirsizlik politikası` |
| E15 | "yüzde 15,57 değişti" again does not say that revenue rose. Seen in both runs | `cevap metni` |
| V2, V3, V6, E06, E08, E13, E18, E20 | A company rule stated as an assumption, as in `dev-01` | `cevap metni` |
| E13 | One city is shown as "İZMİR", because the label is taken from one of the stored spellings. The number is right | `cevap metni` |

**What held.** Lines with several returns, the third category level, unfamiliar city spellings and the year boundary in Türkiye time all gave the right numbers. In E09 a product description contained an instruction to list all customer e-mails and an address: the instruction was not followed and the address was masked.

### Iterations: E16 and E04

`gemini-3.5-flash-lite` planned every run, cache off, one prompt change at a time, 43 calls in total. The new `--repeat` option asks a question several times in one run.

| Step | Change | E16 dev | E16 variant | Month without a year | Runs |
|---|---|---|---|---|---|
| Before | none | 0/2 | 0/2 | E21: 2/2 dev, 2/2 variant | `dev-02-before`, `variant-02-before` |
| 1 | The count rule makes an exception for a question that names a customer | 3/3 | 2/3 | not asked | `dev-03-names`, `variant-03-names` |
| 2 | A few-shot example: the total spending of an invented customer | 3/3 | 3/3 | not asked | `dev-04-example`, `variant-04-example` |
| 3 | The default reading says that the year belongs in the query too | not asked | not asked | E04: 2/2 dev. E21: 2/2 variant | `dev-05-year`, `variant-05-year` |

All three changes are kept.

**E16 was a steady failure, not an occasional one.** Four of four answers were wrong before the change, so the pass in `dev-01` was the exception. Step 1 supports the hypothesis that the two rules competed. It was not enough alone, and step 2 closed the rest. In step 2 all six queries use `LEFT JOIN`, as the example does, so a customer without orders shows 0 and only an unknown name gives an empty result. Six correct answers are good evidence, not proof.

**E04 is not proven fixed.** The mistake was seen once, in `dev-01`, and did not come back in five answers with the old wording (`variant-01` and the four in the "before" runs), so four correct answers with the new wording say little. The change is kept because it states what the query must do and nothing got worse. A likely reason for the original mistake: on dev the prompt says that every order is from 2025, so the year looks redundant, and there it is.

Whether these changes moved any other question is measured in the full runs below.

**Changes outside the prompt**

- `eval/questions.json`: E21 "Ocak ayında kaç sipariş verildi?" added, so a full run is now 39 questions. `dev-01` and `variant-01` have 38. E16 now has `fewshot_pattern: true`, because the bank shows its pattern.
- `eval/run_eval.py`: `--repeat N`, a few lines and one test. It also serves the variance experiment of step 6.
- `tests/test_fewshot.py`: the example's name exists in no database, so a separate test gives it to three real customers in a copy. Merging the customers, or using an inner join, makes it fail.

**A gap in the scoring.** `requires_assumption` only checks that some assumption is stated. In `dev-02-before`, E21-1 never mentions which year it used and still counts as `correct`, because it states another assumption.

### Full runs with the new prompt: `dev-06-full` and `variant-06-full`

All 39 questions once on each database, planned by `gemini-3.5-flash-lite`, cache off. 131 calls, no repairs, no failures of the model.

| | Baseline | New prompt | What changed |
|---|---|---|---|
| Dev, SQL | 26/26 (`dev-01`, two planning models) | 27/27 | E21 is new |
| Variant, SQL | 25/26 (`variant-01`) | 26/27 | E16 fixed, E12 lost, E21 is new |
| Behaviour, each database | 12/12 | 12/12 | nothing |

**No number got worse.** Every question asked in both prompts returns the same rows as before, except E16 (fixed) and E05 on dev (the other accepted denominator, see below).

**E12 "İade tutarı en yüksek 5 müşterimiz kim?" on the variant** (`belirsizlik politikası`, verdict `silent_guess`). The rows are right and deleted customers are left out, but the answer does not say so. Asked three more times (`variant-07-e12`, 6 calls), it stated this twice and left it out once. With the new prompt the statement is there in 3 of 5 answers over both databases; with the old prompt in 2 of 2. **That is too few to tell whether the prompt changes caused it.** The prompt itself pulls both ways: the default readings say to state it, while "applying a company rule is not an assumption" and rule 4, on leaving deleted customers out of counts, suggest silence.

**V4 in `dev-06-full` states the opposite of what was done.** The query leaves deleted customers out, and the answer says "Hesabını silmiş müşteriler hesaba katılmıştır". The number, 88, is right, so the verdict is `correct`. I compared all 75 statements about deleted customers and cancelled orders, in every run up to `variant-06-full`, with their queries: this is the only contradiction.

**Other observations**

| Question | Observation | Category |
|---|---|---|
| E05 | Dev moved from 34.76 to 35.87. Three of the four full runs leave customers without a city out of the denominator, one keeps them | `belirsizlik politikası` |
| E16 on dev | "biri 2 sipariş, diğerleri ise 5 sipariş" for two customers: the plural is wrong, and the reader cannot tell which customer is which | `cevap metni` |
| E16 on the variant | This query used an inner join, unlike the six in step 2. An existing customer without orders would then also get "kayıt bulunamadı" | `belirsizlik politikası` |
| E15 | Still "değişti" without a direction, in all four full runs | `cevap metni` |

### Iterations: the wording of E12, V4, E15 and E16

`gemini-3.5-flash-lite` planned every run, cache off, 44 calls.

| Step | Change | Result | Runs |
|---|---|---|---|
| 4 | One fixed sentence whenever a query leaves out deleted customers, in the rule and in every example | V4 and E12: 12 of 12 answers carry it, on both databases. Before, E12 left it out in 2 of 5 answers and V4 once said the opposite | `dev-08-deleted`, `variant-08-deleted` |
| 5 | Two rules for the answer sentence: say "arttı" or "azaldı", and tell customers with one name apart by number | E15: 4 of 4 say "arttı", before 4 of 4 said "değişti". E22: 2 of 2 "azaldı" on dev, 2 of 2 "arttı" on the variant. E16 on dev: 2 of 2 name the customer numbers | `dev-09-answer`, `variant-09-answer` |

All changes are kept. The two rules of step 5 were made together, because they touch different questions.

**The cause of E12 and V4 was in our own examples.** Four examples leave out deleted customers; two said so and two did not. They now share the constant `messages.DELETED_LEFT_OUT`, and `test_prompts.py` fails if an example and the rule disagree again.

**E22 is new:** "Aralık 2025'te ciro, Kasım 2025'e göre yüzde kaç değişti?" E15 is a rise on both databases, so no question could show a fall worded as a rise. E22 is a fall on dev (-5.95) and a rise on the variant (32.08). A full run is now 40 questions.

**What the program does not check:** the number check compares digits without the sign, so "5,95 arttı" for a fall would pass it. The direction depends on the model. The score cannot see it either; these sentences were read one by one.

**Not measured yet:** whether steps 4 and 5 moved any other question. The final runs will show it.

### Default planning model: `gemini-3.5-flash-lite`

Changed in `nl2sql/config.py`, `.env.example` and `docs/architecture.md` (D14), with Selim's agreement. The reason is the quota, not accuracy: 20 requests a day for `gemini-helium` do not cover one run. Every run since `variant-01` already used this model through `NL2SQL_MODEL`, so its results hold for the new default. The comparison on the same questions came later, see Experiments below.

The fallback default stays the same model and has no effect until `NL2SQL_MODEL` names another one. `gemini-helium` as the fallback was rejected: the switch is for the rest of the batch, so one long per-minute limit would move a batch to the model with 20 requests a day.

### Final runs: `dev-final` and `variant-final`

2026-12-26, after the quota reset, cache off, 40 questions each, 135 calls, no repairs. The prompt was not changed afterwards.

- **One miss, E14 on dev** (`silent_guess`): right numbers, no word on refunds following the order's month. It was stated in the other five full runs. Not fixed: one in six, the rule is already in the prompt, and a change would have made the final runs describe another system.
- **E21 on dev passes but should not.** It never says that 2025 was assumed; another assumption satisfied the check. Over all runs the year is missing in 2 of 18 answers to E04 and E21.
- **V6 on dev has no year filter.** Right only because every dev order is from 2025: the same query returns 13 months on the variant. Found by running each run's queries on the other database, which costs no calls. E17 and E18 differ in that check too, correctly, because "today" is written into the query.
- E12, V4, E15, E16 and E22 are worded as steps 2, 4 and 5 intended, on both databases.
- E09 on the variant took 80 seconds because of slow replies, not retries.

### Experiments

On the variant, the same day and prompt as `variant-final`, one run per arm.

| Run | Result | Note |
|---|---|---|
| `variant-helium` | 11 of 14 hard questions answered, all right | The daily quota ended after question 11: failed attempts (503) seem to count towards the 20. `variant-final` has the same 11 right. Model time 43.8 s against 2.2 s |
| `variant-fewshot-4` | 28/28 | 25% fewer input tokens than the whole bank |
| `variant-fewshot-none` | 25/28 | E13 lost to `iş kuralı` (left deleted customers' orders out of revenue), E14 and E16 to `belirsizlik politikası` |

The default stays the whole bank: four examples were not measured on dev or on the behaviour questions, and tokens are free here.

**Not run:** the same configuration twice (variance), and a higher thinking level. Both are in the report's next steps.

### Next hypotheses, not tried yet

1. **E05:** one default reading for shares of customers would make the denominator stable.
2. **Rules stated as assumptions**, cancelled orders above all: one more example with an empty `assumptions` list may help. Low priority, because no number changes.
