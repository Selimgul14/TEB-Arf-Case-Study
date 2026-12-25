# `nl2sql/`: the assistant package

Module responsibilities and the reasons behind them are in [../docs/architecture.md](../docs/architecture.md). This file holds the rules that keep the package explainable.

## Import direction

```
types, errors, config, messages, turkish     (no imports from the package)
        ↑
guard, executor, pii, schema, schema_select, prompts, fewshot, llm, formatting     (leaf modules)
        ↑
pipeline
        ↑
ask.py, web.py, eval/
```

A leaf module imports from the top row only. Two leaf modules that need to talk do so through `pipeline`, which is the one place that knows the order of the steps. This is what lets one agent rewrite the prompt while another rewrites the executor.

## Conventions

- **One job per module**, stated in its module docstring. A module growing past about 200 lines is doing two jobs.
- **Contracts are data.** Functions exchange the dataclasses in `types.py` and raise the exceptions in `errors.py`. Dicts cross a boundary only as raw LLM JSON, and `pipeline` converts them to a `Plan` immediately.
- **Leaf modules are silent.** They return values and raise errors; the entry points, `ask.py` and `web.py`, are the only places that print.
- **Dependencies are passed in.** `Assistant` receives its LLM client and settings as arguments, which is how the tests substitute the fake LLM. Module-level state is limited to constants.
- **Turkish user-facing text lives in `messages.py`**, so wording changes in one place and the tests can import the same constant they assert on.
- **Type hints on every public function**, written for Python 3.11+ (`str | None`, `list[str]`). 3.11 is the floor because the `google-genai` SDK requires it.
- **A comment explains why.** `# SQLite lower() only folds ASCII, so Turkish letters are mapped by hand` earns its place; `# normalise the city` does not.
- **Every safety claim has a test.** If `docs/architecture.md` or the README says a layer blocks something, a test in `tests/` proves it against the real database.
