# WP-06: Command-line interface

**Status:** todo
**Depends on:** WP-05 (merged)
**Wave:** 4
**Estimated effort:** 45–60 minutes
**Grading weight this serves:** hidden-test accuracy (30%) and runnability (15%). The graders reach the system only through this file

## Goal

`ask.py` at the repository root, supporting the two invocations the brief mandates exactly as written, plus a chat mode as the bonus item. The hidden test is run by a script: an unexpected crash, a wrong key in the JSON, or a mojibake character here costs marks that the rest of the system earned.

## Files you own

`ask.py`, `tests/test_cli.py`

## Specification

```
python ask.py --db PATH --question "TEXT" [--json] [--trace FILE]
python ask.py --db PATH --batch IN.json --out OUT.json [--trace FILE]
python ask.py --db PATH --chat
```

```python
def main(argv: list[str] | None = None, *, llm: LLMClient | None = None) -> int: ...

if __name__ == "__main__":
    sys.exit(main())
```

`main` returns the exit code and takes an optional `llm` so the tests run in-process with `FakeLLM`. Production passes nothing and gets `GeminiClient`.

### Start-up, in this order

1. **UTF-8 streams.** Call `reconfigure(encoding="utf-8", errors="replace")` on `sys.stdout` and `sys.stderr` when they have that method. On Windows a redirected stream defaults to the legacy code page and raises `UnicodeEncodeError` on `ş` or `ı`; this was observed on this machine. It must happen before anything is printed.
2. **`.env`.** `load_dotenv()` from `python-dotenv`. It does not override variables already set, which is the behaviour wanted: a grader's exported key wins over a stray file.
3. **Arguments** with `argparse`. `--db` is required. Exactly one of `--question`, `--batch`, `--chat` is required (a mutually exclusive group). `--out` is required with `--batch` and rejected without it. Help texts are Turkish.
4. **Logging** to stderr at `WARNING`, or `INFO` with `--verbose`, so the fallback warning from the LLM client is visible and stdout stays clean.
5. **Build the assistant** with `build_assistant(args.db, llm=llm)`. A `ConfigError` (missing database, missing key, bad setting) prints its Turkish message to stderr and returns 2.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | The command ran. In batch mode this holds even when individual questions failed; their entries say so |
| 2 | Usage or configuration error: bad arguments, database not found, API key missing, batch file unreadable or malformed |
| 130 | Interrupted with Ctrl+C |

### Single question

Without `--json`, print to stdout:

```
<answer>

SQL:
<sql>
```

The `SQL:` block is omitted when no query ran. With `--json`, print only the five-key object as indented JSON with `ensure_ascii=False`, so a script can parse stdout.

### Batch

1. Read the input with `encoding="utf-8-sig"`, which also accepts a file saved with a byte-order mark by a Windows editor. It must be a JSON list of objects each having a `question`; anything else prints a Turkish error and returns 2. A missing `id` becomes `null`.
2. For each item, in order: `assistant.ask(item["question"], qid=item.get("id"))`, append `answer.to_result()`.
3. **Write the output file after every question**, to a temporary file in the same directory followed by `os.replace`. A run that is interrupted at question 18 of 20 still leaves 17 valid answers on disk, and the file is never half-written.
4. Print one progress line per question to **stderr**: `[3/20] Q3 answered 4.2 sn`.
5. `assistant.ask` does not raise, but wrap the call anyway: if it does, record an entry with `sql` and `rows` set to `null` and `messages.FAILED` as the answer, and continue.
6. The output is a JSON list in input order, written with `ensure_ascii=False, indent=2`, each entry having exactly `id`, `question`, `sql`, `rows`, `answer`.

Questions run one after another. The free tier is rate-limited per minute, so parallel calls would only collide with the limit.

### `--trace FILE`

Optional, for both modes. Writes one JSON object per line: `id`, `status`, `attempts`, `assumptions`, `models`, `llm_calls`, `input_tokens`, `output_tokens`, `llm_seconds`, `db_seconds`, `total_seconds`, `estimated_cost_usd`. Use `dataclasses.asdict(answer.trace)` plus the id.

Diagnostics go here and nowhere else: `results.json` keeps to the five keys (decision D19).

### Chat

A read-eval-print loop for the bonus item, and the one place a clarifying question can actually be answered.

- Prompt `Soru> `; an empty line, `çıkış`, `exit`, or end of input ends the session.
- Print the answer, and the SQL on a following line when there is one.
- When the previous answer's status was `clarified`, treat the next input as the reply to it: call `ask` again with the **original question** and a `context` holding the original question, the assistant's clarifying question, and the user's reply. After that turn, context is cleared.
- Keep it to that. No history beyond one clarification round, no colours, no extra dependencies.

## Tests to write

In-process through `main([...], llm=FakeLLM([...]))` with `capsys` and `tmp_path`, unless marked subprocess.

- **Single question** prints the answer and the SQL block; exit code 0.
- **Refusal** prints the answer and no `SQL:` line.
- **`--json`** prints an object that `json.loads` parses, with exactly the five keys.
- **Batch**: three questions in, three entries out, in order, ids echoed (include one numeric id and one missing id), each with exactly five keys.
- **Batch preserves Turkish**: a question containing `ş ğ ı İ ç ö ü` round-trips; the output file contains those characters literally, not `\u` escapes, and is valid UTF-8.
- **Batch with a refusal** has `"sql": null, "rows": null` for it.
- **Batch survives a failure**: patch `Assistant.ask` to raise on the second question; the output has three entries and the exit code is 0.
- **Incremental write**: patch `Assistant.ask` to raise `KeyboardInterrupt` on the third question; the output file exists and holds the first two entries; exit code 130.
- **BOM input**: a batch file written with `utf-8-sig` is read correctly.
- **Malformed batch file** (not a list; an item without `question`): exit code 2 and a Turkish message on stderr.
- **Missing database**: exit code 2, message contains `bulunamadı`.
- **Missing API key**: pass no `llm`, remove `GEMINI_API_KEY` and `GOOGLE_API_KEY` with `monkeypatch.delenv`, and replace `ask.load_dotenv` with a function that does nothing. Exit code 2, message names `GEMINI_API_KEY`. Patching `load_dotenv` matters: it searches upward from `ask.py`, so without the patch it would find Selim's real `.env`, build a real client, and spend quota from a unit test.
- **`--batch` without `--out`**: argparse usage error.
- **`--trace`** writes one line per question, each parseable JSON with a `status`.
- **Chat**: feed stdin "ambiguous question", "the reply", "çıkış" with a fake scripted as clarify then answer; the second `ask` received a context containing both the clarifying question and the reply.
- **Subprocess, encoding**: `subprocess.run([sys.executable, "ask.py", "--db", "yok.db", "--question", "x"], capture_output=True)` with `PYTHONIOENCODING` removed from the environment. Exit code 2; `stderr.decode("utf-8")` contains `Veritabanı dosyası bulunamadı`. This is the regression test for the Windows console crash.
- **Subprocess, help**: `python ask.py --help` exits 0.

## Acceptance checks

```
python -m pytest tests/test_cli.py -q
python -m pytest -q
python ask.py --help
```

With a key, the two commands from the brief, verbatim:

```
python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"
python ask.py --db ecommerce_dev.db --batch sample_questions.json --out results.json
```

`sample_questions.json` has `id` and `question` plus extra keys, which the batch reader ignores, so it doubles as a batch input. Open `results.json`: seven entries, V1 to V6 with rows, V7 with `sql` and `rows` null and an answer saying the system can only read. Paste the first command's output into your hand-off notes.

## Out of scope

- A web interface. The chat CLI covers the bonus item at a fraction of the cost.
- Scoring. `ask.py` produces answers; `eval/run_eval.py` judges them (WP-07).

## Interview notes for Selim

- "Why write the file after every question?" The grader's run may be killed by a time limit. Seventeen answers on disk beat none.
- "Why exit 0 when a question failed?" The batch did its job; the failure is reported in that question's entry. A non-zero code would make a harness discard the whole file.
- "Why is progress on stderr?" So stdout and the output file stay machine-readable.
- "What was the Windows problem?" Python picks the legacy code page for redirected output, and Turkish letters outside it raise `UnicodeEncodeError`. The fix is one line at start-up and a subprocess test that would have caught it.

## Hand-off notes

_Fill in when done: what you built, deviations and why, the real output of the two brief commands if you had a key, and known gaps._
