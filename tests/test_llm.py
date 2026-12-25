"""GeminiClient against a scripted SDK and a fake clock: no network, no quota, no waiting."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors

from nl2sql import llm, messages
from nl2sql.config import Settings
from nl2sql.errors import ConfigError, LLMError
from nl2sql.llm import GeminiClient

SCHEMA = {"type": "object", "properties": {"sql": {"type": "string"}}, "required": ["sql"]}
GOOD_JSON = '{"sql": "SELECT 1"}'

# Names no real model has, so a test cannot pass because of a default in config.py.
SETTINGS = Settings(
    api_key="test-key",
    model="main",
    answer_model="light",
    fallback_model="spare",
    thinking_level="low",
    min_call_interval_s=4.0,
    llm_max_retries=4,
)


class FakeSDK:
    """Stands in for genai.Client. Results are used in order; an exception is raised."""

    def __init__(self, *results: Any) -> None:
        self._results = list(results)
        self.calls: list[dict[str, Any]] = []
        self.models = self                        # the client calls sdk.models.generate_content

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        result = self._results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    @property
    def models_called(self) -> list[str]:
        return [call["model"] for call in self.calls]


class FakeTime:
    """A clock that moves only when somebody sleeps, and remembers every sleep."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class HTTPError(Exception):
    """Any exception with a `.code`, which is all the client looks at."""

    def __init__(self, code: int, message: str = "server says no") -> None:
        super().__init__(message)
        self.code = code


def reply(text: str | None, prompt: int | None = 10, output: int | None = 5,
          thoughts: int | None = None) -> SimpleNamespace:
    usage = SimpleNamespace(
        prompt_token_count=prompt, candidates_token_count=output, thoughts_token_count=thoughts
    )
    return SimpleNamespace(text=text, usage_metadata=usage)


def make_client(
    *results: Any, settings: Settings = SETTINGS
) -> tuple[GeminiClient, FakeSDK, FakeTime]:
    sdk, time = FakeSDK(*results), FakeTime()
    client = GeminiClient(settings, sdk_client=sdk, sleep=time.sleep, clock=time.clock)
    return client, sdk, time


def with_settings(**changes: Any) -> Settings:
    return replace(SETTINGS, **changes)


# --- Reading the reply ---


def test_json_call_returns_a_dict_and_counts_thinking_as_output():
    client, _, _ = make_client(reply(GOOD_JSON, prompt=100, output=20, thoughts=30))
    response = client.complete("s", "u", schema=SCHEMA)
    assert response.data == {"sql": "SELECT 1"}
    assert (response.input_tokens, response.output_tokens) == (100, 50)
    assert response.model == "main"
    assert response.cached is False


def test_plain_call_returns_text_and_no_data():
    client, _, _ = make_client(reply("Merhaba."))
    response = client.complete("s", "u", role="answer")
    assert response.text == "Merhaba."
    assert response.data is None


def test_missing_token_counts_are_zero():
    client, _, _ = make_client(
        reply("a", prompt=None, output=None), SimpleNamespace(text="b", usage_metadata=None)
    )
    for _ in range(2):
        response = client.complete("s", "u", role="answer")
        assert (response.input_tokens, response.output_tokens) == (0, 0)


def test_seconds_measure_the_model_and_not_our_waiting():
    client, sdk, time = make_client(HTTPError(503), reply("Merhaba."))
    send = sdk.generate_content

    def slow_send(**kwargs: Any) -> Any:
        time.now += 2.0
        return send(**kwargs)

    sdk.generate_content = slow_send
    assert client.complete("s", "u", role="answer").seconds == 2.0


# --- What is sent ---


def test_plan_call_uses_the_main_model_with_thinking():
    client, sdk, _ = make_client(reply(GOOD_JSON))
    client.complete("the system", "the question", schema=SCHEMA, role="plan")
    [call] = sdk.calls
    assert call["model"] == "main"
    assert call["contents"] == "the question"
    assert call["config"].system_instruction == "the system"
    assert call["config"].thinking_config.thinking_level.value == "LOW"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_json_schema == SCHEMA


def test_answer_call_uses_the_light_model_without_thinking():
    client, sdk, _ = make_client(reply("Merhaba."))
    client.complete("s", "u", role="answer")
    [call] = sdk.calls
    assert call["model"] == "light"
    assert call["config"].thinking_config is None
    assert call["config"].response_mime_type is None


def test_empty_thinking_level_sends_none():
    client, sdk, _ = make_client(reply("a"), settings=with_settings(thinking_level=None))
    client.complete("s", "u")
    assert sdk.calls[0]["config"].thinking_config is None


@pytest.mark.parametrize("role", ["plan", "answer"])
def test_no_sampling_options_are_sent(role):
    client, sdk, _ = make_client(reply(GOOD_JSON))
    client.complete("s", "u", schema=SCHEMA, role=role)
    sent = sdk.calls[0]["config"].model_dump(exclude_none=True)
    assert not {"temperature", "top_p", "top_k"} & set(sent)


# --- Throttle ---


def test_second_call_to_the_same_model_waits_for_the_rest_of_the_interval():
    client, _, time = make_client(reply("a"), reply("b"))
    client.complete("s", "u", role="answer")
    time.now += 1.5
    client.complete("s", "u", role="answer")
    assert time.sleeps == [2.5]


def test_calls_to_different_models_do_not_wait_for_each_other():
    client, sdk, time = make_client(reply("a"), reply("b"))
    client.complete("s", "u", role="plan")
    client.complete("s", "u", role="answer")
    assert sdk.models_called == ["main", "light"]
    assert time.sleeps == []


# --- Retry ---


@pytest.mark.parametrize(
    "failure",
    [HTTPError(429), HTTPError(500), HTTPError(503), HTTPError(529), ConnectionError("dropped")],
    ids=["429", "500", "503", "529", "no status code"],
)
def test_temporary_failure_is_retried_after_five_seconds(failure):
    client, sdk, time = make_client(failure, reply("Merhaba."))
    assert client.complete("s", "u", role="answer").text == "Merhaba."
    assert time.sleeps == [5]
    assert len(sdk.calls) == 2


def test_retries_are_bounded_and_the_waits_double():
    client, sdk, time = make_client(*[HTTPError(503)] * 5)
    with pytest.raises(LLMError) as caught:
        client.complete("s", "u")
    assert caught.value.kind == "unavailable"
    assert time.sleeps == [5, 10, 20, 40]
    assert sdk.models_called == ["main"] * 5       # an outage is not a reason to change models


@pytest.mark.parametrize("code", [400, 403, 404])
def test_permanent_client_error_is_not_retried(code):
    client, sdk, time = make_client(HTTPError(code, "no such model"))
    with pytest.raises(LLMError, match=f"{code}.*no such model") as caught:
        client.complete("s", "u")
    assert caught.value.kind == "unavailable"
    assert len(sdk.calls) == 1
    assert time.sleeps == []


def test_api_key_is_masked_in_error_messages():
    client, _, _ = make_client(HTTPError(403, "Consumer 'api_key:test-key' has been suspended."))
    with pytest.raises(LLMError) as caught:
        client.complete("s", "u")
    assert "test-key" not in str(caught.value)
    assert "has been suspended" in str(caught.value)


# --- Quota and fallback ---


def test_exhausted_quota_moves_planning_to_the_fallback_for_good(caplog):
    client, sdk, time = make_client(
        *[HTTPError(429)] * 5, reply(GOOD_JSON), reply(GOOD_JSON)
    )
    with caplog.at_level(logging.WARNING, logger="nl2sql.llm"):
        assert client.complete("s", "u", schema=SCHEMA).model == "spare"
        assert client.complete("s", "u", schema=SCHEMA).model == "spare"
    assert sdk.models_called == ["main"] * 5 + ["spare"] * 2
    assert time.sleeps == [5, 10, 20, 40, 4]       # the last one is the throttle
    assert [record.getMessage() for record in caplog.records] == [
        llm.FALLBACK_WARNING % ("main", "spare")
    ]


def daily_quota_error() -> errors.ClientError:
    """The SDK's own exception, with the quota named only in the details, not the message.

    The body is our best guess at the shape: no real 429 was seen while this was written.
    """
    return errors.ClientError(429, {"error": {
        "code": 429,
        "message": "You exceeded your current quota.",
        "status": "RESOURCE_EXHAUSTED",
        "details": [{"violations": [
            {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}
        ]}],
    }})


@pytest.mark.parametrize(
    "failure",
    [HTTPError(429, "limit: 20 requests per day"), daily_quota_error()],
    ids=["in the message", "in the details"],
)
def test_daily_quota_falls_back_without_waiting(failure):
    client, sdk, time = make_client(failure, reply(GOOD_JSON))
    assert client.complete("s", "u", schema=SCHEMA).model == "spare"
    assert sdk.models_called == ["main", "spare"]
    assert time.sleeps == []


def test_answer_call_has_no_fallback_and_reports_the_quota():
    client, sdk, _ = make_client(*[HTTPError(429)] * 5)
    with pytest.raises(LLMError) as caught:
        client.complete("s", "u", role="answer")
    assert caught.value.kind == "quota"
    assert sdk.models_called == ["light"] * 5


@pytest.mark.parametrize("fallback", [None, "main"], ids=["not configured", "same model"])
def test_without_another_model_the_quota_error_reaches_the_caller(fallback):
    client, sdk, _ = make_client(
        daily_quota_error(), settings=with_settings(fallback_model=fallback)
    )
    with pytest.raises(LLMError) as caught:
        client.complete("s", "u")
    assert caught.value.kind == "quota"
    assert len(sdk.calls) == 1


def test_exhausted_fallback_reports_the_quota():
    client, sdk, _ = make_client(*[daily_quota_error() for _ in range(3)])
    for _ in range(2):
        with pytest.raises(LLMError) as caught:
            client.complete("s", "u")
        assert caught.value.kind == "quota"
    assert sdk.models_called == ["main", "spare", "spare"]


# --- Unusable replies ---


@pytest.mark.parametrize("bad", ["not json", "[1, 2]", "", None])
def test_one_bad_json_reply_is_asked_again(bad):
    client, sdk, _ = make_client(reply(bad), reply(GOOD_JSON))
    assert client.complete("s", "u", schema=SCHEMA).data == {"sql": "SELECT 1"}
    assert len(sdk.calls) == 2


def test_two_bad_json_replies_raise_with_the_start_of_the_text():
    client, sdk, _ = make_client(reply("first"), reply("x" * 500))
    with pytest.raises(LLMError) as caught:
        client.complete("s", "u", schema=SCHEMA)
    assert caught.value.kind == "bad_response"
    assert "x" * 200 in str(caught.value)
    assert "x" * 201 not in str(caught.value)
    assert len(sdk.calls) == 2


def test_empty_plain_reply_is_a_bad_response():
    client, _, _ = make_client(reply(None), reply("  "))
    with pytest.raises(LLMError) as caught:
        client.complete("s", "u", role="answer")
    assert caught.value.kind == "bad_response"


# --- Cache ---


def test_identical_call_is_served_from_the_cache(tmp_path):
    settings = with_settings(llm_cache_dir=str(tmp_path / "cache"))
    client, sdk, time = make_client(reply('{"sql": "ş"}', 7, 3), settings=settings)
    first = client.complete("s", "u", schema=SCHEMA)
    second = client.complete("s", "u", schema=SCHEMA)
    assert len(sdk.calls) == 1
    assert time.sleeps == []
    assert (second.cached, second.seconds) == (True, 0.0)
    assert (second.text, second.data, second.model) == (first.text, first.data, first.model)
    assert (second.input_tokens, second.output_tokens) == (7, 3)


def test_different_question_misses_the_cache(tmp_path):
    settings = with_settings(llm_cache_dir=str(tmp_path))
    client, sdk, _ = make_client(reply("a"), reply("b"), settings=settings)
    assert client.complete("s", "u1").text == "a"
    assert client.complete("s", "u2").text == "b"
    assert len(sdk.calls) == 2


def test_reordered_schema_misses_the_cache(tmp_path):
    settings = with_settings(llm_cache_dir=str(tmp_path))
    client, sdk, _ = make_client(reply("{}"), reply("{}"), settings=settings)
    client.complete("s", "u", schema={"properties": {"a": {}, "b": {}}})
    client.complete("s", "u", schema={"properties": {"b": {}, "a": {}}})
    assert len(sdk.calls) == 2


def test_half_written_cache_file_is_ignored(tmp_path):
    settings = with_settings(llm_cache_dir=str(tmp_path))
    client, _, _ = make_client(reply("a"), reply("b"), settings=settings)
    client.complete("s", "u")
    [cache_file] = tmp_path.iterdir()
    cache_file.write_text('{"text": "a', encoding="utf-8")
    assert client.complete("s", "u").text == "b"


def test_nothing_is_written_without_a_cache_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client, _, _ = make_client(reply("a"))
    client.complete("s", "u")
    assert list(tmp_path.iterdir()) == []


# --- Construction ---


def test_missing_api_key_is_a_config_error():
    with pytest.raises(ConfigError) as caught:
        GeminiClient(with_settings(api_key=None))
    assert str(caught.value) == messages.API_KEY_MISSING


def test_sdk_is_built_with_the_key_the_timeout_and_a_single_attempt(monkeypatch):
    built: dict[str, Any] = {}
    monkeypatch.setattr(llm.genai, "Client", lambda **kwargs: built.update(kwargs))
    GeminiClient(with_settings(llm_timeout_s=1.5))
    assert built["api_key"] == "test-key"
    assert built["http_options"].timeout == 1500                 # milliseconds
    assert built["http_options"].retry_options.attempts == 1


# --- The real API ---


@pytest.mark.live
def test_live_json_call_returns_the_schema_fields():
    client = GeminiClient(Settings(api_key=os.environ["GEMINI_API_KEY"]))
    schema = {
        "type": "object",
        "properties": {"city": {"type": "string"}, "letters": {"type": "integer"}},
        "required": ["city", "letters"],
    }
    response = client.complete(
        "Reply with a city and the number of letters in its name.",
        "Türkiye'nin başkenti neresi?",
        schema=schema,
    )
    assert set(response.data) == {"city", "letters"}
    assert json.loads(response.text) == response.data
    assert response.input_tokens > 0 and response.output_tokens > 0
