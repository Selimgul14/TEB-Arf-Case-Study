"""The shared contracts behave as every other module assumes they do."""

from __future__ import annotations

import importlib
import json
import pkgutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from dotenv import dotenv_values

import nl2sql
from nl2sql import messages
from nl2sql.config import Settings, estimate_cost_usd
from nl2sql.errors import ConfigError
from nl2sql.turkish import city_norm_sql, fold_tr
from nl2sql.types import Answer, LLMResponse
from tests.fakes import FakeLLM, plan_reply

# Every variable of the Configuration table in docs/architecture.md, each with a value
# that differs from its default.
EVERY_VARIABLE = {
    "GEMINI_API_KEY": "test-key",
    "NL2SQL_MODEL": "model-a",
    "NL2SQL_ANSWER_MODEL": "model-b",
    "NL2SQL_FALLBACK_MODEL": "model-c",
    "NL2SQL_THINKING_LEVEL": "high",
    "NL2SQL_MIN_CALL_INTERVAL_S": "0.5",
    "NL2SQL_LLM_MAX_RETRIES": "1",
    "NL2SQL_LLM_TIMEOUT_S": "30",
    "NL2SQL_MAX_ROWS": "10",
    "NL2SQL_QUERY_TIMEOUT_S": "0.3",
    "NL2SQL_MAX_REPAIRS": "0",
    "NL2SQL_ANSWER_ROWS": "7",
    "NL2SQL_FEWSHOT_K": "-1",
    "NL2SQL_LLM_CACHE_DIR": ".llm_cache",
}

TRICKY_STRINGS = ["ESKİŞEHİR", "IĞDIR", " Çorum ", "ŞANLIURFA", "", "\tAnkara\n"]


def open_read_only(path: str) -> closing[sqlite3.Connection]:
    return closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True))


# --- types ---


def test_result_has_exactly_the_five_keys_of_the_brief():
    answer = Answer(id="Q1", question="Kaç ürün var?", sql="SELECT 1", rows=[[1]], answer="Bir ürün.")
    result = answer.to_result()
    assert list(result) == ["id", "question", "sql", "rows", "answer"]
    assert json.loads(json.dumps(result, ensure_ascii=False)) == result


# --- config ---


def test_empty_environment_gives_the_defaults():
    assert Settings.from_env({}) == Settings()


def test_every_variable_is_read():
    assert Settings.from_env(EVERY_VARIABLE) == Settings(
        api_key="test-key",
        model="model-a",
        answer_model="model-b",
        fallback_model="model-c",
        thinking_level="high",
        min_call_interval_s=0.5,
        llm_max_retries=1,
        llm_timeout_s=30.0,
        max_rows=10,
        query_timeout_s=0.3,
        max_repairs=0,
        answer_rows=7,
        fewshot_k=-1,
        llm_cache_dir=".llm_cache",
    )


def test_env_example_lists_every_variable_with_its_default(repo_root):
    example = dotenv_values(repo_root / ".env.example", encoding="utf-8")
    assert set(example) == set(EVERY_VARIABLE)
    assert Settings.from_env(example) == Settings()


def test_empty_value_switches_an_optional_setting_off():
    settings = Settings.from_env({"NL2SQL_FALLBACK_MODEL": "", "NL2SQL_THINKING_LEVEL": ""})
    assert settings.fallback_model is None
    assert settings.thinking_level is None


def test_empty_value_of_a_required_setting_means_the_default():
    settings = Settings.from_env({"NL2SQL_MODEL": "", "NL2SQL_MAX_ROWS": " "})
    assert settings.model == Settings().model
    assert settings.max_rows == Settings().max_rows


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("NL2SQL_MAX_ROWS", "abc"),
        ("NL2SQL_MAX_ROWS", "10.5"),
        ("NL2SQL_MAX_ROWS", "-1"),
        ("NL2SQL_QUERY_TIMEOUT_S", "nan"),
        ("NL2SQL_QUERY_TIMEOUT_S", "inf"),
        ("NL2SQL_FEWSHOT_K", "abc"),
    ],
)
def test_bad_number_raises_config_error_naming_the_variable(name, value):
    with pytest.raises(ConfigError, match=name):
        Settings.from_env({name: value})


def test_google_api_key_is_used_only_when_gemini_api_key_is_absent():
    assert Settings.from_env({"GOOGLE_API_KEY": "g"}).api_key == "g"
    assert Settings.from_env({"GEMINI_API_KEY": "", "GOOGLE_API_KEY": "g"}).api_key == "g"
    assert Settings.from_env({"GEMINI_API_KEY": "a", "GOOGLE_API_KEY": "g"}).api_key == "a"


def test_api_key_never_appears_in_the_settings_repr():
    assert "secret" not in repr(Settings(api_key="secret"))


def test_cost_estimate_uses_the_paid_tier_prices():
    assert estimate_cost_usd("gemini-helium", 1_000_000, 1_000_000) == 9.0
    assert estimate_cost_usd("unknown-model", 1_000_000, 1_000_000) == 0.0


# --- messages ---


def test_read_only_message_contains_its_key_phrase():
    assert messages.READ_ONLY_KEYPHRASE in messages.READ_ONLY


# --- package ---


@pytest.mark.parametrize("name", [module.name for module in pkgutil.iter_modules(nl2sql.__path__)])
def test_module_imports(name):
    importlib.import_module(f"nl2sql.{name}")


# --- turkish ---


def test_city_expression_equals_the_one_in_the_data_notes(repo_root):
    def without_whitespace(text: str) -> str:
        return "".join(text.split())

    notes = (repo_root / "docs" / "data-notes.md").read_text(encoding="utf-8")
    assert without_whitespace(city_norm_sql("c.city")) in without_whitespace(notes)


def test_sql_and_python_folding_agree(dev_db_path):
    with open_read_only(dev_db_path) as connection:
        cities = [row[0] for row in connection.execute("SELECT DISTINCT city FROM customers")]
        for text in cities + TRICKY_STRINGS:
            in_sql = connection.execute(f"SELECT {city_norm_sql('?')}", (text,)).fetchone()[0]
            assert in_sql == fold_tr(text), repr(text)


def test_dev_database_folds_to_twelve_cities(dev_db_path):
    with open_read_only(dev_db_path) as connection:
        cities = connection.execute("SELECT DISTINCT city FROM customers WHERE city IS NOT NULL")
        assert len({fold_tr(row[0]) for row in cities}) == 12


# --- test infrastructure ---


def test_fake_llm_replays_its_script_and_records_the_calls():
    plan = plan_reply(sql="SELECT 1", assumptions=["Varsayım."])
    fake = FakeLLM([plan, "Bir.", ValueError("boom")])

    assert fake.complete("s1", "u1", schema={"type": "object"}) == LLMResponse(
        text=json.dumps(plan, ensure_ascii=False),
        data=plan,
        model="fake",
        input_tokens=100,
        output_tokens=20,
    )
    reply = fake.complete("s2", "u2", role="answer")
    assert (reply.text, reply.data) == ("Bir.", None)
    with pytest.raises(ValueError, match="boom"):
        fake.complete("s3", "u3")

    assert fake.calls[0] == {
        "system": "s1", "user": "u1", "schema": {"type": "object"}, "role": "plan",
    }
    assert [call["role"] for call in fake.calls] == ["plan", "answer", "plan"]


def test_fake_llm_counts_the_call_that_found_no_reply_left():
    fake = FakeLLM([])
    with pytest.raises(AssertionError, match="ran out of replies"):
        fake.complete("s", "u")
    assert len(fake.calls) == 1


def test_dev_database_has_the_six_tables(dev_db_path):
    """A canary: it fails loudly if someone moves or replaces the file."""
    with open_read_only(dev_db_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            )
        }
    assert tables == {"categories", "customers", "products", "orders", "order_items", "returns"}
