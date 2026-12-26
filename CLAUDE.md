# Kuzey Market natural-language SQL assistant

A take-home case study for an AI Engineer position, due **Monday 28 December 2026**. A Turkish question becomes SQLite SQL, runs read-only, and is answered in Turkish. Graders run it automatically on a hidden database with the same schema and different data, then interview Selim about the code for 45 minutes.

## Read before you work

- [docs/brief.md](docs/brief.md): requirements, business rules, CLI contract, grading weights. Read at the start of every session.
- [docs/work-packages/README.md](docs/work-packages/README.md): the build plan. You implement exactly one work package; this tells you which files are yours and what must exist first.
- [docs/architecture.md](docs/architecture.md): pipeline, module boundaries, and each design decision with its reason. Read before touching `nl2sql/`, `ask.py`, `web.py` or `eval/`.
- [docs/data-notes.md](docs/data-notes.md): data traps and the canonical SQL for each business rule. Read before writing SQL, prompt text, a few-shot example or an eval question.
- [PRODUCT.md](PRODUCT.md) and [docs/web-design-brief.md](docs/web-design-brief.md): who the web page is for, how it looks, and why. Read before touching `web_static/`.

## Three tests for every change

1. **Explainable.** Selim defends every line in the interview. Write the boring version: standard library first, small functions, one job per module, and a comment giving the *why* wherever the code alone does not show it. A reviewer asking "why is this here?" finds the answer in a comment, your hand-off notes, or the decisions in `docs/architecture.md`.
2. **Generalises.** The hidden database has different rows, categories, cities and totals. Code and prompts carry *patterns*; concrete values are read from the database at run time. Dev-database numbers live in tests and eval expectations only.
3. **Fails closed.** When a safety check cannot decide, the query does not run and the user gets a plain Turkish explanation. A wrong refusal costs one answer; a wrong execution costs the safety grade.

## Hard constraints

- **CLI contract:** `python ask.py --db <path> --question "<text>"` and `python ask.py --db <path> --batch <in.json> --out <out.json>` work exactly as in the brief. Each `results.json` entry has exactly the keys `id`, `question`, `sql`, `rows`, `answer`.
- **Free to run:** the only LLM is the Gemini API free tier, with the key read from `GEMINI_API_KEY`. Every test runs offline against the fake LLM, so `pytest` costs no quota.
- **Dependencies:** `google-genai`, `python-dotenv`, `pytest`. A new one needs a reason Selim can give in the interview; write it in your hand-off notes.
- **The dev database is evidence.** Open it with `mode=ro`. A test that needs a writable database copies it to a temp directory first.
- **UTF-8 everywhere.** This is Windows and the default console encoding crashes on Turkish letters. Files are opened with `encoding="utf-8"`, JSON is written with `ensure_ascii=False`, and `ask.py` reconfigures stdout and stderr to UTF-8.
- **Languages:** code, comments, commit messages and these agent docs are English. Everything a user or grader reads is Turkish: answers, CLI messages, README, evaluation report, design note.
- **Honest reporting.** Every number in a report comes from a run whose output file is committed. A gap you could not close goes under "Bilinen eksikler" in the README; the brief rewards that over a polished claim.

## Working protocol

1. Work on a branch named `wp/NN-short-name`, cut from the latest `main`.
2. Edit the files your work package owns. When the task forces a change elsewhere, make the smallest one and record it in your hand-off notes. The contracts in `nl2sql/types.py` are frozen after WP-01: changing one needs Selim's agreement first.
3. Finish when every acceptance check in your work package passes and `python -m pytest` is green. Then fill in the **Hand-off notes** section of your work-package file and set its `Status` line to `done`.
4. Commit on your branch with imperative English subjects. Pushing, pull requests and merging to `main` are Selim's, unless he asked you to do them.

## Commands

```
python -m pip install -r requirements.txt
python -m pytest
python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"
python web.py --db ecommerce_dev.db
```
