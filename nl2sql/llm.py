"""Gemini API client: JSON output, throttle, retry, model fallback, token counts, disk cache.

To check an API key from the command line:  python -m nl2sql.llm "Merhaba"
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from nl2sql import messages
from nl2sql.config import Settings
from nl2sql.errors import ConfigError, LLMError
from nl2sql.types import LLMResponse, Role

# Named in full because __name__ is "__main__" when this file runs as the smoke command.
log = logging.getLogger("nl2sql.llm")

# Turkish because the CLI shows warnings to the user.
FALLBACK_WARNING = "%s modelinin kotası doldu; SQL üretimine %s ile devam ediliyor."


class GeminiClient:
    """The LLMClient that talks to the Gemini API and survives its free-tier limits."""

    def __init__(
        self,
        settings: Settings,
        *,
        sdk_client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Prepare the client, or raise ConfigError when no API key is set.

        Only the tests pass the keyword arguments: a fake SDK, and a sleep that does not wait.
        """
        if sdk_client is None:
            if not settings.api_key:
                raise ConfigError(messages.API_KEY_MISSING)
            sdk_client = genai.Client(
                api_key=settings.api_key,
                http_options=types.HttpOptions(
                    timeout=int(settings.llm_timeout_s * 1000),  # the SDK takes milliseconds
                    # One attempt: retrying is our job, because the fallback has to know
                    # when the retries have run out.
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        self._sdk = sdk_client
        self._settings = settings
        self._sleep = sleep
        self._clock = clock
        self._plan_model = settings.model            # changes once, when the quota runs out
        self._last_call: dict[str, float] = {}       # model name -> time of its last request

    def complete(
        self,
        system: str,
        user: str,
        *,
        schema: dict[str, Any] | None = None,
        role: Role = "plan",
    ) -> LLMResponse:
        """Send one prompt and return the reply, or raise LLMError.

        With a schema the reply is JSON, parsed into `data`. `seconds` is the time the model
        took; our own waiting between calls is not in it.
        """
        if role == "answer":
            # Wording a sentence needs no reasoning, so no thinking level is sent.
            return self._ask(self._settings.answer_model, system, user, schema, None)

        thinking_level = self._settings.thinking_level
        fallback = self._settings.fallback_model
        try:
            return self._ask(self._plan_model, system, user, schema, thinking_level)
        except LLMError as error:
            if error.kind != "quota" or not fallback or fallback == self._plan_model:
                raise
        # The switch is permanent: a used-up quota stays used up for the rest of the day, and
        # later questions should not pay for the retries again.
        log.warning(FALLBACK_WARNING, self._plan_model, fallback)
        self._plan_model = fallback
        return self._ask(fallback, system, user, schema, thinking_level)

    def _ask(
        self,
        model: str,
        system: str,
        user: str,
        schema: dict[str, Any] | None,
        thinking_level: str | None,
    ) -> LLMResponse:
        """Answer from the cache, or call one model and remember its reply."""
        cache_file = None
        if self._settings.llm_cache_dir:
            key = _cache_key(model, system, user, schema, thinking_level)
            cache_file = Path(self._settings.llm_cache_dir) / f"{key}.json"
            cached = _read_cache(cache_file)
            if cached is not None:
                return cached

        config = _build_config(system, schema, thinking_level)
        try:
            response = self._call(model, user, config, schema)
        except LLMError as error:
            if error.kind != "bad_response":
                raise
            # The same prompt can get a different reply, so one more try is worth its quota.
            log.debug("%s, asking once more", error)
            response = self._call(model, user, config, schema)

        if cache_file:
            _write_cache(cache_file, response)
        return response

    def _call(
        self,
        model: str,
        user: str,
        config: types.GenerateContentConfig,
        schema: dict[str, Any] | None,
    ) -> LLMResponse:
        """Get one reply from the SDK and turn it into an LLMResponse."""
        reply, seconds = self._send_with_retries(model, user, config)
        text = reply.text or ""
        usage = reply.usage_metadata
        return LLMResponse(
            text=text,
            data=_parse_reply(model, text, schema),
            model=model,
            input_tokens=_count(usage, "prompt_token_count"),
            # Thinking tokens are reported separately but billed as output.
            output_tokens=_count(usage, "candidates_token_count")
            + _count(usage, "thoughts_token_count"),
            seconds=seconds,
        )

    def _send_with_retries(
        self, model: str, user: str, config: types.GenerateContentConfig
    ) -> tuple[Any, float]:
        """Return the SDK's reply and the seconds it took, retrying what may still succeed."""
        max_retries = self._settings.llm_max_retries
        attempt = 0
        while True:
            self._throttle(model)
            started = self._clock()
            try:
                reply = self._sdk.models.generate_content(
                    model=model, contents=user, config=config
                )
                return reply, self._clock() - started
            # Everything is caught because a failure must reach the caller as an LLMError. A
            # dropped connection has no type of its own to name here: it comes from whichever
            # HTTP library the SDK found installed (httpx or httpx2).
            except Exception as error:
                if attempt == max_retries or not _may_succeed_later(error):
                    raise self._as_llm_error(model, error) from error
                # 5, 10, 20, 40: together longer than the one-minute window of a rate limit.
                delay = min(60, 5 * 2**attempt)
                attempt += 1
                log.debug(
                    "%s: %s, retry %d of %d in %d s",
                    model, _status_code(error) or type(error).__name__, attempt, max_retries, delay,
                )
                self._sleep(delay)

    def _throttle(self, model: str) -> None:
        """Wait until this model may be called again. Per model, because the limits are."""
        if model in self._last_call:
            next_call = self._last_call[model] + self._settings.min_call_interval_s
            wait = next_call - self._clock()
            if wait > 0:
                self._sleep(wait)
        self._last_call[model] = self._clock()

    def _as_llm_error(self, model: str, error: Exception) -> LLMError:
        code = _status_code(error)
        detail = getattr(error, "message", None) or f"{type(error).__name__}: {error}"
        # Google can quote the key back ("Consumer 'api_key:...' has been suspended"), and
        # this text ends up in traces that are committed with the evaluation runs.
        if self._settings.api_key:
            detail = detail.replace(self._settings.api_key, "***")
        return LLMError(
            "quota" if code == 429 else "unavailable",
            f"{model}: HTTP {code}: {detail}" if code else f"{model}: {detail}",
        )


def _build_config(
    system: str, schema: dict[str, Any] | None, thinking_level: str | None
) -> types.GenerateContentConfig:
    """The request options. No temperature: current models ignore it."""
    config = types.GenerateContentConfig(system_instruction=system)
    if schema is not None:
        config.response_mime_type = "application/json"
        config.response_json_schema = schema
    if thinking_level:
        config.thinking_config = types.ThinkingConfig(thinking_level=thinking_level)
    return config


def _parse_reply(model: str, text: str, schema: dict[str, Any] | None) -> dict[str, Any] | None:
    """The JSON object in the reply, or None when plain text was asked for."""
    if schema is None and text.strip():
        return None
    if schema is not None:
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict):
            return data
    raise LLMError("bad_response", f"{model}: unusable reply: {text[:200]!r}")


def _count(usage: Any, field: str) -> int:
    """A token count. The API leaves a field out when it has nothing to report."""
    return getattr(usage, field, None) or 0


def _status_code(error: Exception) -> int | None:
    """The HTTP status, or None when the request never got an answer."""
    return getattr(error, "code", None)


def _may_succeed_later(error: Exception) -> bool:
    """True when sending the same request again after a pause could work."""
    code = _status_code(error)
    if code == 429:
        # A daily quota does not come back within a minute. The SDK puts the whole error body
        # into str(error), so this also sees the quota id, e.g. "...RequestsPerDay...".
        return not re.search(r"per ?day", str(error), re.IGNORECASE)
    return code is None or code >= 500


def _cache_key(
    model: str,
    system: str,
    user: str,
    schema: dict[str, Any] | None,
    thinking_level: str | None,
) -> str:
    """Everything that shapes the reply, so that any prompt change misses the cache.

    The schema's keys are not sorted: the model fills them in order, so reordering them
    can change the reply.
    """
    parts = json.dumps([model, system, user, schema, thinking_level], ensure_ascii=False)
    return hashlib.sha256(parts.encode("utf-8")).hexdigest()


def _read_cache(path: Path) -> LLMResponse | None:
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):  # ValueError: a file cut short by Ctrl+C
        return None
    return LLMResponse(**stored, cached=True)


def _write_cache(path: Path, response: LLMResponse) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stored = {
        "text": response.text,
        "data": response.data,
        "model": response.model,
        "input_tokens": response.input_tokens,
        "output_tokens": response.output_tokens,
    }
    path.write_text(json.dumps(stored, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    """Send one text to the answer model, to show that the API key works."""
    # The Windows console encoding cannot print every Turkish letter.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    # Show the retries, so that waiting for a busy server does not look like a hang.
    logging.basicConfig(format="%(message)s")
    log.setLevel(logging.DEBUG)
    load_dotenv()

    text = " ".join(sys.argv[1:]) or "Merhaba, bir cümleyle kendini tanıt."
    try:
        response = GeminiClient(Settings.from_env()).complete("", text, role="answer")
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 2
    except LLMError as error:
        print(f"{messages.LLM_UNAVAILABLE}\n{error}", file=sys.stderr)
        return 1
    print(f"Model: {response.model}")
    print(f"Yanıt: {response.text}")
    print(f"Token: {response.input_tokens} girdi, {response.output_tokens} çıktı")
    print(f"Süre: {response.seconds:.1f} sn")
    return 0


if __name__ == "__main__":
    sys.exit(main())
