# `tests/`: offline proof

Tests are a bonus item in the brief "especially for the safety layer", and the cheapest way for Selim to demonstrate a claim in the interview.

- **Offline and free.** Every test uses the fake LLM from `tests/fakes.py`. A test that needs the real Gemini API is marked `@pytest.mark.live` and is skipped unless `GEMINI_API_KEY` is set and `--live` is passed.
- **Fast.** The whole suite runs in seconds, so every agent runs it before every commit. The one deliberately slow case, the query timeout, uses a timeout of a fraction of a second.
- **Against the real database.** Safety tests run on `ecommerce_dev.db`, opened through the same `Database` class the pipeline uses. A test that attempts a write first copies the file to `tmp_path`, then asserts the copy's SHA-256 is unchanged afterwards.
- **One behaviour per test, named for it:** `test_delete_is_blocked_by_authorizer`, `test_email_column_cannot_be_read`. The name is the sentence Selim says in the interview.
- **Each safety layer is tested alone.** Disable the static guard and show the authorizer still blocks the write; that independence is the design's main claim.
- **Dev-database numbers are welcome here.** Asserting that the 2025 revenue query returns 7658155.47 is a good test. The same number in `nl2sql/` is a bug.
