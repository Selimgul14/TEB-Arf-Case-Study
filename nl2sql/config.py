"""Settings, read from environment variables, and the price table for cost estimates."""

from __future__ import annotations

import math
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from nl2sql import messages
from nl2sql.errors import ConfigError


@dataclass(frozen=True)
class Settings:
    """Everything that can be tuned without editing code. Defaults live here and only here."""

    # repr=False keeps the key out of tracebacks, logs and failed-assertion output.
    api_key: str | None = field(default=None, repr=False)
    # Not the stronger gemini-helium: its free tier allows 20 requests a day (WP-08), so a
    # batch of more than 20 questions would change models halfway.
    model: str = "gemini-3.5-flash-lite"
    answer_model: str = "gemini-3.5-flash-lite"
    # Only matters when NL2SQL_MODEL names another model.
    fallback_model: str | None = "gemini-3.5-flash-lite"
    thinking_level: str | None = "low"
    min_call_interval_s: float = 4.0
    llm_max_retries: int = 4
    llm_timeout_s: float = 90.0
    max_rows: int = 500
    query_timeout_s: float = 5.0
    max_repairs: int = 2
    answer_rows: int = 50
    fewshot_k: int = 0                          # 0 sends the whole bank, negative sends none
    llm_cache_dir: str | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        """Read settings from `env`, or from the process environment when it is None.

        A missing API key is not an error here: the tests and the gold-SQL check run
        without one, and GeminiClient raises when a key is actually needed.
        """
        if env is None:
            env = os.environ
        return cls(
            api_key=(
                _optional_text(env, "GEMINI_API_KEY", None)
                or _optional_text(env, "GOOGLE_API_KEY", None)
            ),
            model=_text(env, "NL2SQL_MODEL", cls.model),
            answer_model=_text(env, "NL2SQL_ANSWER_MODEL", cls.answer_model),
            fallback_model=_optional_text(env, "NL2SQL_FALLBACK_MODEL", cls.fallback_model),
            thinking_level=_optional_text(env, "NL2SQL_THINKING_LEVEL", cls.thinking_level),
            min_call_interval_s=_number(
                env, "NL2SQL_MIN_CALL_INTERVAL_S", float, cls.min_call_interval_s
            ),
            llm_max_retries=_number(env, "NL2SQL_LLM_MAX_RETRIES", int, cls.llm_max_retries),
            llm_timeout_s=_number(env, "NL2SQL_LLM_TIMEOUT_S", float, cls.llm_timeout_s),
            max_rows=_number(env, "NL2SQL_MAX_ROWS", int, cls.max_rows),
            query_timeout_s=_number(env, "NL2SQL_QUERY_TIMEOUT_S", float, cls.query_timeout_s),
            max_repairs=_number(env, "NL2SQL_MAX_REPAIRS", int, cls.max_repairs),
            answer_rows=_number(env, "NL2SQL_ANSWER_ROWS", int, cls.answer_rows),
            fewshot_k=_number(env, "NL2SQL_FEWSHOT_K", int, cls.fewshot_k, allow_negative=True),
            llm_cache_dir=_optional_text(env, "NL2SQL_LLM_CACHE_DIR", cls.llm_cache_dir),
        )


# Values are stripped because `set NAME=value ` in the Windows shell keeps the trailing space.


def _text(env: Mapping[str, str], name: str, default: str) -> str:
    """A setting that must have a value: unset and empty both mean the default."""
    return env.get(name, "").strip() or default


def _optional_text(env: Mapping[str, str], name: str, default: str | None) -> str | None:
    """A setting that can be switched off: unset means the default, empty means None."""
    if name not in env:
        return default
    return env[name].strip() or None


def _number(
    env: Mapping[str, str],
    name: str,
    parse: Callable[[str], int | float],
    default: int | float,
    *,
    allow_negative: bool = False,
) -> int | float:
    """A numeric setting: unset and empty mean the default, anything unusable raises."""
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = parse(raw)
    except ValueError as error:
        raise ConfigError(messages.BAD_SETTING.format(name=name, value=raw)) from error
    # float() also accepts "nan" and "inf", which would silently switch a limit off.
    if not allow_negative and not 0 <= value < math.inf:
        raise ConfigError(messages.BAD_SETTING.format(name=name, value=raw))
    return value


PRICES_USD_PER_1M: dict[str, tuple[float, float]] = {   # (input, output), paid tier, 2026-12-25
    "gemini-helium": (1.50, 7.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.8-flash": (0.75, 3.75),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """What these tokens would cost on the paid tier; 0.0 for a model we have no price for.

    The project runs on the free tier and pays nothing. The estimate shows what the same
    traffic would cost in production.
    """
    input_price, output_price = PRICES_USD_PER_1M.get(model, (0.0, 0.0))
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000
