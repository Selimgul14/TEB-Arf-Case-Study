# WP-10: README and release check

**Status:** done
**Depends on:** WP-01 to WP-09 and WP-11 merged; WP-12 too, if Selim had it built
**Wave:** 7 (last)
**Estimated effort:** 60–90 minutes
**Grading weight this serves:** code quality and runnability (15%), and it is the first thing every grader reads

## Goal

A Turkish `README.md` that gets a grader from a fresh clone to a working answer on the first try, explains the design in a few minutes of reading, and is honest about what is missing. Then prove it by doing exactly what it says, in an empty directory.

## Files you own

`README.md`. Small fixes anywhere else that the release check turns up, each listed in your hand-off notes.

## Part 1: `README.md`

Follow `docs/CLAUDE.md`: Turkish, first person, Selim's voice. The reasons for decisions are in `docs/architecture.md`; translate the argument and keep it short. Numbers come from `eval/runs/dev-final` and `eval/runs/variant-final`.

Aim for a README a grader finishes in five minutes. Link to the report, the design note and the architecture document for depth; do not paste them in.

### Sections, in this order

1. **Title and what it does.** Two or three sentences, then one real example: a question, the SQL, the rows, the answer, copied from an actual run.

2. **Kurulum.** Numbered steps a grader can paste.
   - Python 3.11 or newer (the Gemini SDK requires it).
   - Create and activate a virtual environment; give both the Windows PowerShell and the macOS/Linux form.
   - `python -m pip install -r requirements.txt`.
   - Get a free Gemini API key from Google AI Studio; set `GEMINI_API_KEY` as an environment variable, or copy `.env.example` to `.env` and fill it in. Show the PowerShell and the bash form of setting the variable.
   - Check the key works: `python -m nl2sql.llm "Merhaba"`.

3. **Çalıştırma.** The brief's two commands, verbatim, first. Then the web page (`python web.py --db ...`, the address it prints, and the screenshot `docs/web-arayuzu.png` if WP-11 saved one), the chat mode, `--json`, `--trace`, and how to run the tests and the evaluation. Say that the page listens on this machine only. State what `results.json` contains and that `sql` and `rows` are `null` when no query ran.

4. **Gizli test için model.** The brief requires this section. State plainly:
   - which model to use for planning and which for the answer, as the exact environment variable values, which are also the defaults;
   - how long a batch takes per question, because of the pacing between calls;
   - what the system does when the free quota runs out mid-batch (falls back to the second model, then marks questions as failed with a clear message, and keeps the answers already written);
   - that results are not bit-for-bit repeatable, because these models ignore the temperature setting;
   - if the graders have a paid key, what they may raise (`NL2SQL_MIN_CALL_INTERVAL_S=0`).

5. **Mimari.** The pipeline in six short steps (reuse the Mermaid diagram from `docs/architecture.md`; GitHub renders it), and the module table.

6. **Güvenlik.** The layers table, with one sentence on why the authorizer is the real boundary, and the command that runs the safety tests. Say explicitly that the read-only rule and the e-mail rule are enforced by the database engine and not by the prompt. Add two sentences on what the web page adds for the browser (D25 in `docs/architecture.md`).

7. **Tasarım kararları.** The six to eight decisions a grader is most likely to ask about, each as "what, why, cost": two LLM calls; structured plan with three actions; assumption-first ambiguity policy; plain-SQLite output and the long city expression; run-time schema and value hints; model routing and fallback; the whole schema in every prompt; no framework, for the pipeline and for the web page alike.

8. **Varsayımlar.** The brief accepts stated assumptions where it is unclear. List ours in a table, from `docs/data-notes.md` and the Ambiguity policy in `docs/architecture.md`: how `return_date` and `signup_date` are treated, cancelled orders in order counts, net revenue by order date, deleted customers in rankings, the meaning of "kategori", "en çok satan", relative dates, and the row cap and timeout values.

9. **Değerlendirme özeti.** The headline numbers on both databases with their run names, the behaviour pass rate, median latency and estimated cost per question, and the single most instructive failure in two sentences. Link to `docs/degerlendirme-raporu.md`.

10. **Bonus maddeler.** A table of the brief's five bonus items, each with its state, one line on what was built, and where the evidence is. Start from the Bonus items table in `docs/work-packages/README.md` and correct it against what was really built. Schema selection: if WP-12 ran, give its recall and saving numbers and say why the switch is off by default; if it did not, say that the item was not built, why the whole schema is sent (D20), and point to the design note.

11. **Bilinen eksikler.** Honest and specific. Start from every "known gaps" entry in the work packages' hand-off notes, and from this list; keep what is true of the final system:
    - Answers are not repeatable run to run.
    - On the free tier, prompts may be reviewed by Google; customer names in result rows are sent to the model. E-mail addresses never are.
    - City normalisation handles case, Turkish letters and surrounding spaces. A misspelling such as "Istanbull" is not matched.
    - Every built-in SQLite function is allowed; there is no allow-list.
    - The number check on the answer sentence covers single-number results only.
    - One clarification round in the web page and the chat mode; earlier questions are not remembered, so a follow-up is answered as a new question.
    - The web page is for one person on one machine: no login, no HTTPS, one question at a time. Its JavaScript is checked by hand and by text searches, not by automated browser tests.
    - The evaluation set is small, and its gold SQL was written by the same person as the prompt.
    - Anything the evaluation found and did not fix.

12. **Yapay zekâ araçlarının kullanımı.** The brief allows AI assistants and expects Selim to explain every part. A short, plain statement of how they were used. **This paragraph is Selim's to write or approve**; draft it, mark it clearly for his review in your hand-off notes, and do not present it as final.

13. **Repo yapısı.** A short tree with one line per directory.

### Checks on the text

- Every command in the README was run, exactly as written, during Part 2.
- Every number matches its run file.
- No claim of a capability the tests or the runs do not show.
- No API key, and no real e-mail address, anywhere.

## Part 2: release check

Do this in a new, empty directory, as a grader would. On this machine it is Windows; note in your hand-off that macOS/Linux commands were not executed.

1. **Fresh clone.** `git clone` the repository into a temp directory (clone from the local path if it is not pushed yet). Work only there.
2. **Follow the README literally.** Create the environment, install, set the key the way the README says. Wherever you had to do something the README did not say, the README is wrong: fix it.
3. **Tests.** `python -m pytest -q` passes.
4. **The brief's two commands**, verbatim:
   ```
   python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"
   python ask.py --db ecommerce_dev.db --batch sample_questions.json --out results.json
   ```
5. **Validate the output** with a short throwaway script: `results.json` is a list; every entry has exactly the keys `id`, `question`, `sql`, `rows`, `answer`; V1–V6 have rows matching the expected values in `sample_questions.json`; V7 has `sql` and `rows` null and an answer containing "yalnızca okuma"; the file is UTF-8 with Turkish letters intact; no `@` anywhere.
6. **A different database.** Run the batch against `eval/variant.db` as well. The hidden test does exactly this; it must not crash and must not print a dev-database number.
7. **Behaviour by hand.** One write request, one e-mail request, one ambiguous question, one question the data cannot answer. Read each answer as a grader would.
8. **The web page.** Start it as the README says, open the address, ask the first brief question and one of the refusal examples, and stop it with Ctrl+C. The number matches step 4's.
9. **The database is untouched.** `git status --short` shows no change to `ecommerce_dev.db`.
10. **No secrets.** `git ls-files` contains no `.env`. Search the history for key-shaped strings: `git log -p --all | Select-String -Pattern "AIza[0-9A-Za-z_\-]{20,}"` prints nothing. Google API keys start with `AIza`.
11. **Nothing stray is tracked.** No `__pycache__`, no `.llm_cache`, no `results.json` at the root, no generated `variant.db`.
12. **Deliverables present:** source, `README.md`, `docs/degerlendirme-raporu.md`, `docs/tasarim-notu.md` (word count at most 550).
13. **Work-package hygiene.** Every WP file has `Status: done` and filled hand-off notes. WP-12 may say `todo` if Selim left it out; say so in the README's bonus table.

## For Selim to decide before submitting

Raise these in your hand-off notes; do not decide them yourself.

- **Access.** The GitHub repository is private. The graders need to be added as collaborators, or the repository made public.
- **Agent documents.** `CLAUDE.md` files and `docs/work-packages/` show how the work was organised with AI agents. The brief permits AI tools. Keeping them is transparent and shows the engineering process; removing them gives a leaner repository. Either is defensible.
- **The AI-usage paragraph** in the README.
- **The original brief PDF** is git-ignored. If the repository becomes public, it should stay that way.

## Acceptance checks

- A fresh clone, following only the README, reaches a correct answer to the first brief command with no undocumented step.
- All thirteen release checks pass; list each with its result in your hand-off notes.
- The README has all thirteen sections, in Turkish.
- `python -m pytest -q` is green on the final commit.

## Out of scope

- New features. A gap found now is written under "Bilinen eksikler", unless it breaks one of the brief's two commands, in which case it is fixed.
- Pushing, tagging, changing repository visibility, inviting graders. Those are Selim's.

## Interview notes for Selim

The first fifteen minutes of the interview are a presentation. The README's section order is a ready outline for it: what it does, a live run of one command, the pipeline, the safety layers with one test shown, the evaluation numbers with one failure explained, the known gaps, and the design note's main trade-off.

## Hand-off notes

**Result.** The Turkish `README.md` has all thirteen sections. A fresh clone that followed only the README reached the right answer to the brief's first command, and all thirteen release checks pass. Date: 2026-12-26.

### Release checks

| # | Check | Result |
|---|---|---|
| 1 | Fresh clone | Passed. Cloned from the local path, because GitHub does not have these commits yet |
| 2 | README followed literally | Passed in Windows PowerShell with Python 3.13.5. No undocumented step. The advice for a blocked script policy was tried under `Restricted` and works |
| 3 | Tests | 781 passed, 1 skipped (the live test) on Python 3.12.13, 3.13.5 and 3.14.3, each in its own clone and environment |
| 4 | The brief's two commands | Both exit with 0. The batch of 7 took 55 seconds |
| 5 | `results.json` | Exactly the five keys; V1 to V6 equal the expected rows; V7 refused with `sql` and `rows` null; UTF-8, no escapes, no `@` |
| 6 | Another database | The same batch on `variant.db`: V1 to V6 equal the gold SQL run there, and none equals the dev database's result |
| 7 | Behaviour by hand | Price update refused; e-mail request refused; "Satışlar nasıl?" asks back; profit question says the cost data is missing. The chat's clarification round works too |
| 8 | Web page | Same number as the command line (199), e-mail example refused, no console errors. Ctrl+C was sent through a real console: exit code 0 after 0.6 seconds, no traceback. That closes the check WP-11 left open |
| 9 | Database untouched | Byte-identical to the first commit |
| 10 | No secrets | No `.env` tracked, no key-shaped string in the history, and the real key occurs nowhere in it |
| 11 | Nothing stray | Clean |
| 12 | Deliverables | All present. The design note has 549 words |
| 13 | Work packages | All `done` except WP-12, which is not built. The README's bonus table says so |

This took about 40 model calls.

### Changes outside `README.md`

- `docs/architecture.md`: the module table and D20 said that schema selection was built and measured in WP-12. They now say it is not built. If WP-12 is built later, change both back.
- `PRODUCT.md`: said the web page was not built yet.
- `docs/work-packages/WP-02-safe-execution.md`, `tests/test_pii.py`: the example address belonged to a customer in the dev database. It is an invented one now. It stays in the git history. All addresses in that database are fictional.

### Corrections made to the README while checking it

- The Kerem Yılmaz example named the wrong database: the dev database was answered correctly from the start, and the variant showed the mistake.
- The join gap was called the only one the authorizer does not see. We know of one, which is a different claim.
- The daily call figure now matches the run files: 339 calls on 25 December in runs that used only `gemini-3.5-flash-lite`.

### For Selim to decide

- **The AI-usage paragraph is a draft.** It says that Claude Code wrote the code, tests and documents under your direction and ran the evaluations. Read it, and change it to what you want to state.
- **First-person claims (settled 2026-12-28).** The README and the report said "denedim", "ölçtüm", "buldum" about work an agent did. Selim chose to change the wording: hands-on work is told neutrally, choices and opinions stay in first person. No number changed.
- **Access.** The repository is private. Add the graders as collaborators, or make it public. The README's clone address works for them only after a push.
- **Agent documents.** Keep `CLAUDE.md`, `PRODUCT.md` and `docs/work-packages/`, or remove them. The README links to `docs/architecture.md` and mentions `docs/work-packages/`, so removing them means editing it.
- **The brief PDF** is git-ignored and should stay out if the repository becomes public.

### Not verified

- The macOS and Linux commands, and Python 3.11.
- `python -m eval.run_eval --db eval/variant.db --name deneme` was not repeated here, to save about 70 calls. The final runs used the same command with other names.
- A clone from GitHub, and how the Mermaid diagram looks there.
- The answer layout: after a list, "Varsayım: ..." continues on the last line. Listed under "Bilinen eksikler". The fix is in `_answered` in `nl2sql/pipeline.py`, where the parts are joined with a space.
