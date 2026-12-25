# WP-03: Gemini client

**Status:** todo
**Depends on:** WP-01
**Wave:** 2 (parallel with WP-02, WP-04, WP-07, WP-09)
**Estimated effort:** 60–75 minutes
**Grading weight this serves:** hidden-test accuracy (30%) through reliability, and the latency and cost bonus

## Goal

One class, `GeminiClient`, that turns a prompt into a reply on the Gemini API free tier and survives that tier's limits: it paces its calls, retries what is worth retrying, falls back to a second model when the first runs out of quota, and reports tokens and seconds for every call. A batch of hidden-test questions must finish even when the quota is tight; a crash or a hang there loses the whole accuracy grade.

## Files you own

`nl2sql/llm.py`, `tests/test_llm.py`

## Background

Read the section "The LLM: Gemini API free tier" in `docs/architecture.md` first. It was compiled from Google's documentation on 2026-12-25 and **nothing in it was run against the live API**. The facts this WP leans on:

- The SDK is `google-genai` (`from google import genai`, `from google.genai import types, errors`).
- The call is `client.models.generate_content(model=..., contents=..., config=types.GenerateContentConfig(...))`.
- JSON output: `response_mime_type="application/json"` plus `response_json_schema=<dict>`.
- `temperature`, `top_p` and `top_k` are deprecated on current models and silently ignored. Send none of them.
- Thinking: `thinking_config=types.ThinkingConfig(thinking_level="low")`. It cannot be disabled on Gemini 4 models, and sending `thinking_budget` together with `thinking_level` is a 400 error.
- Usage: `response.usage_metadata.prompt_token_count`, `.candidates_token_count`, `.thoughts_token_count`. Any of them can be `None`.
- Errors: `errors.APIError` carries `.code` (HTTP status) and `.message`. 429 is quota or rate limit, 5xx is the server.
- Google's documentation says the SDK retries transient errors automatically; the SDK source says it does not unless `retry_options` is set. The two disagree, so this client sets the SDK to a single attempt and owns the retry loop, where it is visible and testable.
- Rate limits apply per project. The daily quota resets at midnight Pacific time, so a daily-quota 429 will not clear by waiting a minute.

### Step 0: live check

If `GEMINI_API_KEY` is available in your environment, before writing the class run a ten-line script that makes one JSON call to `gemini-helium` and one plain call to `gemini-3.5-flash-lite`, and prints the reply and `usage_metadata`. Confirm the model ids exist, the config field names are accepted, and note what a real response looks like. If a model id is rejected, list the available ones with `client.models.list()` and tell Selim before continuing; the default models in `nl2sql/config.py` depend on this.

If no key is available, build against the fake SDK client described under Tests, and put "live check not done" at the top of your hand-off notes so Selim runs it.

Compare the installed SDK against this document as you go (`help(types.GenerateContentConfig)`, the README in the installed package). Where they differ, the installed SDK wins; record the difference.

## Specification

```python
class GeminiClient:
    def __init__(self, settings: Settings, *, sdk_client=None,
                 sleep=time.sleep, clock=time.monotonic) -> None: ...

    def complete(self, system: str, user: str, *, schema: dict | None = None,
                 role: Role = "plan") -> LLMResponse: ...
```

`sdk_client`, `sleep` and `clock` exist so the tests can inject a fake SDK, record sleeps without waiting, and control time. Production code passes none of them.

### Construction

- `settings.api_key` missing and no `sdk_client` given: raise `ConfigError(messages.API_KEY_MISSING)`.
- Create the SDK client with the key passed explicitly (`genai.Client(api_key=settings.api_key, http_options=...)`), a request timeout of `settings.llm_timeout_s` (the SDK takes milliseconds), and retry options set to one attempt.
- `self._plan_model = settings.model`. This is the one piece of mutable state: it changes when the client falls back.

### Model routing

| `role` | Model | Thinking |
|---|---|---|
| `"plan"` | `self._plan_model`, which starts as `settings.model` and becomes `settings.fallback_model` after quota exhaustion | `settings.thinking_level` when set |
| `"answer"` | `settings.answer_model` | none sent; the model's default applies |

Planning needs reasoning and gets the stronger model. Wording a sentence around a number does not, so it goes to the lighter model with the larger quota. This halves the load on the scarce model.

### One call, step by step

1. **Cache lookup**, when `settings.llm_cache_dir` is set. The key is the SHA-256 of `json.dumps([model, system, user, schema, thinking_level], sort_keys=True, ensure_ascii=False)`. A hit returns the stored reply as an `LLMResponse` with `cached=True` and `seconds=0.0`, and skips everything below.
2. **Throttle.** Keep the time of the last call per model. Sleep until `settings.min_call_interval_s` has passed since that model's last call. Pacing per model matters because limits are per model.
3. **Call** `generate_content` and time it with `clock`.
4. **Read the reply.** `text = response.text or ""`. With a `schema`, parse `json.loads(text)` and require a `dict`. Empty text or invalid JSON is a bad response: retry it once, then raise `LLMError("bad_response", ...)` including the first 200 characters of the text.
5. **Count tokens.** `input_tokens = prompt_token_count or 0`; `output_tokens = (candidates_token_count or 0) + (thoughts_token_count or 0)`, because thinking is billed as output.
6. **Cache store**, when enabled: write `{text, data, model, input_tokens, output_tokens}` as UTF-8 JSON to `<cache_dir>/<key>.json`, creating the directory if needed.
7. Return `LLMResponse(text, data, model, input_tokens, output_tokens, seconds)`.

### Retry and fallback

Read the status code with a small helper, `getattr(exc, "code", None)`, so that the tests can raise any exception with a `.code` attribute.

| Failure | Action |
|---|---|
| 429 whose message names a per-day quota | Waiting will not help. Skip the retries and go straight to fallback |
| 429 otherwise, 500, 502, 503, 504, or a transport error with no status code | Sleep `min(60, 5 * 2 ** attempt)` seconds (5, 10, 20, 40) and retry, up to `settings.llm_max_retries` times |
| Any other 4xx (400 bad request, 403 permission or verification, 404 unknown model) | No retry: the same request will fail the same way. Raise `LLMError("unavailable", ...)` with the status code and the server's message |
| Retries exhausted on a 429, `role == "plan"`, a fallback model is configured and is not already in use | Set `self._plan_model` to the fallback, log one warning, and run the call again with a fresh retry budget |
| Retries exhausted otherwise | Raise `LLMError("quota", ...)` for 429, `LLMError("unavailable", ...)` for the rest |

The fallback is sticky: once the main model's quota is gone it stays gone for the rest of the day, so later questions should not pay the retry delay again.

Detecting a per-day quota: Google's 429 body is not documented in enough detail to rely on. Check the exception's message and details for `PerDay` or `per day`, case-insensitively. If the live check lets you see a real 429, adjust the check to what you observe and record the body in your hand-off notes. When the check does not match, the ordinary backoff path still ends in the fallback, only later.

Report through `logging.getLogger("nl2sql.llm")`: a warning on fallback, debug lines for retries. The CLI decides where logs go.

### Smoke command

Make the module runnable: `python -m nl2sql.llm "Merhaba, bir cümleyle kendini tanıt."` loads `.env`, sends the text with `role="answer"`, and prints the model name, the reply, the token counts and the seconds. This is the command the README gives graders to check their key, and the first thing Selim runs after creating his.

## Tests to write

All offline. Build a fake SDK client inside the test file: an object whose `.models.generate_content(**kwargs)` pops scripted results, either a response object with `.text` and `.usage_metadata` (use `types.SimpleNamespace`) or an exception with a `.code`. Pass `sleep=recorded.append` and a controllable `clock`.

- A JSON call returns `data` as a dict and the token counts, with thinking tokens added to output.
- A plain call returns `text` and `data is None`.
- `role="plan"` sends `settings.model` and a thinking config; `role="answer"` sends `settings.answer_model` and no thinking config. Assert on the recorded `kwargs`.
- No `temperature`, `top_p` or `top_k` appears in the config sent.
- `usage_metadata` fields that are `None` count as 0.
- The throttle sleeps for the remaining interval on the second call to the same model, and does not sleep between calls to two different models.
- A 503 followed by a success: one sleep of 5 seconds, then the reply.
- 429 on every attempt with a fallback configured: after `llm_max_retries` sleeps the next call goes to the fallback model, succeeds, and the following `plan` call goes to the fallback directly.
- A 429 whose message contains `PerDay`: falls back with no backoff sleep.
- 429 on every attempt for `role="answer"`: raises `LLMError` with `kind == "quota"`.
- A 400 raises `LLMError("unavailable")` after exactly one call.
- Invalid JSON twice raises `LLMError("bad_response")`; invalid JSON once then valid JSON succeeds.
- With `llm_cache_dir` set, the second identical call makes no SDK call and returns `cached=True`; a different `user` text misses.
- A missing API key raises `ConfigError`.
- One test marked `@pytest.mark.live`: a real JSON call with a two-field schema returns a dict with those fields.

## Acceptance checks

```
python -m pytest tests/test_llm.py -q
python -m pytest -q
python -m nl2sql.llm "Merhaba"            # needs GEMINI_API_KEY; skip and note it if you have none
python -m pytest tests/test_llm.py --live -q   # same
```

## Out of scope

- Prompt text (WP-04) and what the pipeline does with a reply (WP-05).
- Streaming, tool calling, multi-turn history. One stateless call is the whole interface.
- Supporting other providers. `LLMClient` is a protocol so that one could be added; name that in your hand-off notes as the extension point and build nothing for it.

## Interview notes for Selim

- "Why your own retry loop when the SDK has one?" The documentation and the source disagree about the default, and the fallback decision needs to know when retries ran out. A loop we wrote is one we can explain and test.
- "Why two models?" Free-tier quota is per model. The reasoning step gets the strong model; the wording step uses the light one. The fallback keeps a batch alive when the strong model's daily quota ends.
- "Why no temperature 0?" The current models ignore it. Determinism cannot be configured, so the evaluation measures variance and the cache gives repeatability during development.
- "What does the cache risk?" A cached reply hides variance and can mask a prompt change that was not part of the key. The key includes the full prompt, and real evaluation runs record whether the cache was on.
- "What about the data sent to Google?" On the free tier prompts may be reviewed by people. E-mail addresses never leave the machine; customer names in result rows do. That is accepted for fictional data and called out in the README and the design note.

## Hand-off notes

_Fill in when done. Start with: live check done or not done; the model ids confirmed; **Selim's real free-tier limits from AI Studio for both models (RPM, TPM, RPD)**; any difference between the installed SDK and this document; what a real 429 body looked like if you saw one._
