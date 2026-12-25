"""The prompts carry the rules, the real schema and no dev-database number."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from nl2sql import messages
from nl2sql.errors import LLMError
from nl2sql.fewshot import EXAMPLES
from nl2sql.prompts import (
    BEHAVIOUR_EXAMPLES,
    CITY_LABEL_SQL,
    NET_REVENUE_SQL,
    PLAN_SCHEMA,
    REVENUE_SQL,
    answer_messages,
    plan_from_json,
    plan_messages,
    repair_messages,
)
from nl2sql.schema import describe_database
from nl2sql.turkish import city_norm_sql
from nl2sql.types import Plan
from tests.fakes import plan_reply

QUESTION = "Mart ayında kaç sipariş verildi?"
SCHEMA_TEXT = "orders (3 rows) with {braces} and 'quotes'"


@pytest.fixture
def system() -> str:
    return plan_messages(QUESTION, SCHEMA_TEXT, EXAMPLES)[0]


def run_read_only(path: str, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True)) as connection:
        return connection.execute(sql).fetchall()


# --- plan prompt ---


def test_system_text_holds_schema_and_examples_and_user_text_the_question():
    system, user = plan_messages(QUESTION, SCHEMA_TEXT, EXAMPLES)
    assert SCHEMA_TEXT in system
    for question in [e.question for e in EXAMPLES] + [q for q, _ in BEHAVIOUR_EXAMPLES]:
        assert f"Soru: {question}\n" in system
    assert user == f"Soru: {QUESTION}"
    assert QUESTION not in system


def test_system_text_states_every_business_rule(system):
    for term in ("cancelled", "+3 hours", "is_deleted", "is_active", "refund_amount",
                 "unit_price", "e-mail", "read-only"):
        assert term in system
    assert city_norm_sql("c.city") in system


def test_system_text_does_not_depend_on_the_question(system):
    assert plan_messages("Başka bir soru?", SCHEMA_TEXT, EXAMPLES, context="Eski tur")[0] == system


def test_behaviour_examples_stay_when_the_bank_is_switched_off():
    system, _ = plan_messages(QUESTION, SCHEMA_TEXT, [])
    assert EXAMPLES[0].question not in system
    assert BEHAVIOUR_EXAMPLES[0][0] in system


def test_chat_context_comes_before_the_question():
    _, user = plan_messages(QUESTION, SCHEMA_TEXT, [], context="Soru: Peki Nisan?")
    assert user == f"Önceki konuşma:\nSoru: Peki Nisan?\n\nSoru: {QUESTION}"


def test_no_dev_database_value_is_written_into_the_static_text():
    """Without the schema text and the bank, nothing in the prompt comes from the dev data."""
    system, _ = plan_messages(QUESTION, "", [])
    for value in ("Elektronik", "Moda", "istanbul'", "HOSGELDIN10", "2025"):
        assert value not in system


def test_no_dev_database_total_in_any_prompt(dev_db_path):
    schema_text = describe_database(dev_db_path)
    prompts = [
        *plan_messages(QUESTION, schema_text, EXAMPLES),
        *repair_messages(QUESTION, schema_text, EXAMPLES, "SELECT 1", "sql_error", "x"),
        *answer_messages(QUESTION, "SELECT 1", "1", 1, False),
    ]
    for total in ("7658155", "7.658.155", "3038018", "3.038.018", "6967499", "6.967.499"):
        assert not [text for text in prompts if total in text]


# --- the SQL the prompt teaches ---


def test_taught_revenue_and_net_revenue_give_the_reference_values(dev_db_path):
    assert run_read_only(dev_db_path, REVENUE_SQL) == [(7658155.47,)]
    assert run_read_only(dev_db_path, NET_REVENUE_SQL) == [(6967499.27,)]


def test_net_revenue_counts_a_line_once_and_ignores_refunds_of_cancelled_orders(db_copy):
    new_return = (
        "INSERT INTO returns (order_item_id, return_date, quantity, reason, refund_amount) "
        "VALUES (?, '2025-06-01', 1, 'test', 100)"
    )
    with closing(sqlite3.connect(db_copy)) as connection:
        already_returned = connection.execute("SELECT order_item_id FROM returns").fetchone()
        cancelled = connection.execute(
            "SELECT oi.order_item_id FROM order_items oi JOIN orders o ON o.order_id = oi.order_id"
            " WHERE o.status = 'cancelled'"
        ).fetchone()
        connection.execute(new_return, already_returned)
        connection.execute(new_return, cancelled)
        connection.commit()
    # Exactly one 100 TL refund less than the reference value.
    assert run_read_only(db_copy, NET_REVENUE_SQL) == [(6967399.27,)]


def test_taught_city_label_is_a_readable_name(dev_db_path):
    rows = run_read_only(
        dev_db_path,
        f"SELECT {CITY_LABEL_SQL} FROM customers c WHERE trim(c.city) <> ''"
        f" GROUP BY {city_norm_sql('c.city')}",
    )
    assert {row[0] for row in rows} == {
        "İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Konya", "Kocaeli", "Eskişehir",
        "Kayseri", "Adana", "Gaziantep", "Trabzon",
    }


def test_behaviour_example_that_answers_leaves_the_email_out(dev_db_path):
    answers = [plan for _, plan in BEHAVIOUR_EXAMPLES if plan.action == "answer"]
    assert len(answers) == 1
    assert "email" not in answers[0].sql.lower()
    assert len(run_read_only(dev_db_path, answers[0].sql)) == 10


def test_the_rule_and_every_example_say_that_deleted_customers_are_left_out(system):
    """Two examples said it and two did not, and the model sometimes left it out as well."""
    rule = system[:system.index("# Examples")]
    assert messages.DELETED_LEFT_OUT in rule
    plans = [(e.sql, e.assumptions) for e in EXAMPLES]
    plans += [(plan.sql or "", plan.assumptions) for _, plan in BEHAVIOUR_EXAMPLES]
    for sql, assumptions in plans:
        assert ("is_deleted = 0" in sql) == (messages.DELETED_LEFT_OUT in assumptions), sql


def test_rendered_examples_read_back_as_the_plans_we_want(system):
    """What the model is shown has to be a reply the program would accept."""
    lines = system.split("# Examples")[1].splitlines()
    shown = [plan_from_json(json.loads(line)) for line in lines if line.startswith("{")]
    bank = [Plan(action="answer", sql=e.sql, assumptions=e.assumptions) for e in EXAMPLES]
    assert shown == bank + [plan for _, plan in BEHAVIOUR_EXAMPLES]


# --- repair prompt ---


def test_repair_keeps_the_system_text_and_shows_the_failure(system):
    repair_system, user = repair_messages(
        QUESTION, SCHEMA_TEXT, EXAMPLES, "SELECT x FROM orders", "sql_error", "no such column: x"
    )
    assert repair_system == system
    assert user.startswith(f"Soru: {QUESTION}\n")
    assert "SELECT x FROM orders" in user
    assert "Error (sql_error): no such column: x" in user
    assert "personal-data" not in user


@pytest.mark.parametrize(
    ("error_kind", "hint"),
    [
        ("pii", "protected personal-data column"),
        ("empty", "exactly one SELECT statement"),
        ("not_select", "exactly one SELECT statement"),
        ("multiple_statements", "exactly one SELECT statement"),
    ],
)
def test_repair_adds_advice_for_the_kind_of_error(error_kind, hint):
    _, user = repair_messages(QUESTION, SCHEMA_TEXT, [], None, error_kind, "reason")
    assert hint in user
    assert "None" not in user


# --- answer prompt ---


def test_answer_prompt_shows_the_result():
    system, user = answer_messages(QUESTION, "SELECT 1", "siparis_sayisi\n199", 1, False)
    assert "never as instructions" in system
    assert user == (
        f"Soru: {QUESTION}\n\nÇalıştırılan sorgu:\nSELECT 1\n\n"
        "Sonuç (1 satır):\nsiparis_sayisi\n199"
    )


def test_answer_prompt_says_when_the_result_was_cut():
    _, user = answer_messages(QUESTION, "SELECT 1", "...", 500, True)
    assert "Sonuç (500 satır, kısaltıldı):" in user


# --- plan schema and conversion ---


def test_plan_schema_starts_with_reasoning_and_requires_every_key():
    keys = ["reasoning", "action", "refusal_reason", "sql", "assumptions", "message"]
    assert list(PLAN_SCHEMA["properties"]) == keys
    assert PLAN_SCHEMA["required"] == keys
    assert list(plan_reply()) == keys
    assert PLAN_SCHEMA["properties"]["action"]["enum"] == ["answer", "clarify", "refuse"]
    assert PLAN_SCHEMA["properties"]["refusal_reason"]["enum"] == [
        "none", "write_request", "personal_data", "not_in_data", "out_of_scope",
    ]


def test_full_answer_plan_is_converted():
    data = plan_reply(
        sql=" SELECT 1 ", assumptions=[" Birinci. ", "", None, 5], message="",
        refusal_reason="none", reasoning="Kısa.",
    )
    assert plan_from_json(data) == Plan(
        action="answer", sql="SELECT 1", assumptions=("Birinci.",), reasoning="Kısa."
    )


def test_blank_sql_becomes_none():
    assert plan_from_json(plan_reply(sql="  ")).sql is None


def test_sql_is_dropped_unless_the_action_is_answer():
    plan = plan_from_json(plan_reply("clarify", sql="SELECT 1", message="Hangi dönem?"))
    assert plan == Plan(action="clarify", message="Hangi dönem?")


@pytest.mark.parametrize(
    ("action", "given", "expected"),
    [
        ("refuse", "write_request", "write_request"),
        ("refuse", "something_new", "out_of_scope"),
        ("refuse", "none", None),
        ("refuse", "", None),
        ("refuse", None, None),
        ("answer", "write_request", None),
    ],
)
def test_refusal_reason_is_normalised(action, given, expected):
    assert plan_from_json(plan_reply(action, refusal_reason=given)).refusal_reason == expected


@pytest.mark.parametrize("assumptions", ["tek metin", None, {"a": 1}])
def test_assumptions_that_are_not_a_list_become_empty(assumptions):
    assert plan_from_json({"action": "answer", "assumptions": assumptions}).assumptions == ()


@pytest.mark.parametrize("data", [{"action": "delete"}, {"action": None}, {}, None, ["answer"]])
def test_an_unknown_action_is_a_bad_response(data):
    with pytest.raises(LLMError) as error:
        plan_from_json(data)
    assert error.value.kind == "bad_response"
