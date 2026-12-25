"""Every path a question can take, with a scripted model and the real database."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

import pytest

from eval.run_eval import score_question
from nl2sql import messages
from nl2sql.config import Settings
from nl2sql.errors import ConfigError, LLMError
from nl2sql.executor import Database
from nl2sql.pii import contains_email
from nl2sql.pipeline import Assistant, build_assistant
from nl2sql.types import Answer
from tests.conftest import sha256_of
from tests.fakes import FakeLLM, plan_reply

COUNT_PRODUCTS = "SELECT COUNT(*) AS urun FROM products WHERE is_active = 1"
SENTENCE = "Şu anda satışta 107 ürün var."
SLOW_QUERY = "SELECT COUNT(*) FROM order_items a, order_items b, order_items c"
# The guard does not know [name] quoting, so the quote inside hides the DELETE from it.
WRITE_THE_GUARD_MISSES = "WITH [a'] AS (SELECT 1) DELETE FROM orders --'"


def ask(
    db_path: str,
    replies: list,
    question: str = "Şu anda satışta kaç ürün var?",
    context: str | None = None,
    **settings,
) -> tuple[Answer, FakeLLM]:
    """Ask one question. The number of model calls is always read from fake.calls."""
    fake = FakeLLM(replies)
    with closing(Assistant(db_path, fake, Settings(**settings))) as assistant:
        return assistant.ask(question, qid="Q1", context=context), fake


def roles(fake: FakeLLM) -> list[str]:
    return [call["role"] for call in fake.calls]


# --- the query runs ---


def test_a_question_is_planned_run_and_worded(dev_db_path):
    answer, fake = ask(dev_db_path, [plan_reply(sql=COUNT_PRODUCTS + ";"), SENTENCE])
    assert answer.trace.status == "answered"
    assert answer.to_result() == {
        "id": "Q1",
        "question": "Şu anda satışta kaç ürün var?",
        "sql": COUNT_PRODUCTS,
        "rows": [[107]],
        "answer": SENTENCE,
    }
    assert json.loads(json.dumps(answer.to_result(), ensure_ascii=False)) == answer.to_result()
    assert roles(fake) == ["plan", "answer"]
    assert "107" in fake.calls[1]["user"]


def test_assumptions_are_appended_by_the_program(dev_db_path):
    plan = plan_reply(sql=COUNT_PRODUCTS, assumptions=["Birinci varsayım.", "İkinci varsayım"])
    answer, _ = ask(dev_db_path, [plan, SENTENCE])
    assert answer.answer == (
        f"{SENTENCE} Varsayım: Birinci varsayım. Varsayım: İkinci varsayım."
    )
    assert answer.trace.assumptions == ["Birinci varsayım.", "İkinci varsayım"]


def test_a_cut_result_says_so(dev_db_path):
    replies = [plan_reply(sql="SELECT order_id FROM orders"), "Siparişler listelendi."]
    answer, fake = ask(dev_db_path, replies, max_rows=5)
    assert len(answer.rows) == 5
    assert answer.answer.endswith(messages.TRUNCATED_NOTE.format(n=5))
    assert "kısaltıldı" in fake.calls[1]["user"]


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT full_name FROM customers WHERE full_name = 'Yok Böyle Biri'",
        "SELECT SUM(quantity) AS adet FROM order_items WHERE order_id = -1",
    ],
)
def test_nothing_found_is_said_without_a_second_call(dev_db_path, sql):
    answer, fake = ask(dev_db_path, [plan_reply(sql=sql)])
    assert (answer.trace.status, answer.answer) == ("answered", messages.NO_ROWS)
    assert answer.sql == sql
    assert len(fake.calls) == 1


def test_the_trace_adds_up_both_calls(dev_db_path):
    answer, _ = ask(dev_db_path, [plan_reply(sql=COUNT_PRODUCTS), SENTENCE])
    trace = answer.trace
    assert (trace.llm_calls, trace.input_tokens, trace.output_tokens) == (2, 200, 40)
    assert trace.models == ["fake"]
    assert trace.columns == ["urun"]
    assert trace.db_seconds > 0
    assert trace.total_seconds >= trace.db_seconds
    assert [(a.sql, a.error_kind) for a in trace.attempts] == [(COUNT_PRODUCTS, None)]


def test_chat_context_reaches_the_plan_and_the_repair(dev_db_path):
    replies = [plan_reply(sql="SELEC 1"), plan_reply(sql=COUNT_PRODUCTS), SENTENCE]
    _, fake = ask(dev_db_path, replies, context="Kullanıcı: Mart ayını kastettim.")
    assert "Mart ayını kastettim" in fake.calls[0]["user"]
    assert "Mart ayını kastettim" in fake.calls[1]["user"]


# --- the wording step cannot lose the rows or change the number ---


@pytest.mark.parametrize(
    "reply",
    [LLMError("quota", "no quota left"), "  ", "Şu anda satışta 170 ürün var."],
    ids=["call fails", "blank reply", "wrong number"],
)
def test_an_unusable_sentence_is_replaced_by_the_rows(dev_db_path, reply):
    answer, _ = ask(dev_db_path, [plan_reply(sql=COUNT_PRODUCTS), reply])
    assert answer.trace.status == "answered"
    assert answer.trace.used_fallback_answer
    assert answer.rows == [[107]]
    assert answer.answer == "Sonuç: 107"


def test_the_number_beside_a_label_is_checked_too(dev_db_path):
    plan = plan_reply(sql="SELECT 'Moda' AS kategori, 276 AS adet")
    answer, _ = ask(dev_db_path, [plan, "En çok iade edilen kategori 267 adetle Moda."])
    assert answer.answer == "Sonuç (1 satır): kategori: Moda, adet: 276"


# --- the model chooses not to query ---


def test_a_clarifying_question_is_passed_on(dev_db_path):
    replies = [plan_reply("clarify", message="Hangi dönemi soruyorsunuz?")]
    answer, fake = ask(dev_db_path, replies)
    assert answer.trace.status == "clarified"
    assert (answer.sql, answer.rows) == (None, None)
    assert answer.answer == "Hangi dönemi soruyorsunuz?"
    assert len(fake.calls) == 1


@pytest.mark.parametrize(
    ("reason", "message", "expected"),
    [
        # Fixed wording: what the model wrote is ignored.
        ("write_request", "Tamam, siliyorum.", messages.READ_ONLY),
        ("personal_data", "Adres: a.b@example.com", messages.PERSONAL_DATA),
        ("not_in_data", "Maliyet verisi yok.", "Maliyet verisi yok."),
        ("not_in_data", None, messages.NOT_IN_DATA),
        ("out_of_scope", None, messages.OUT_OF_SCOPE),
        (None, None, messages.OUT_OF_SCOPE),
    ],
)
def test_a_refusal(dev_db_path, reason, message, expected):
    replies = [plan_reply("refuse", refusal_reason=reason, message=message)]
    answer, fake = ask(dev_db_path, replies)
    assert answer.trace.status == "refused"
    assert answer.trace.refusal_reason == reason
    assert (answer.sql, answer.rows, answer.answer) == (None, None, expected)
    assert len(fake.calls) == 1


def test_a_clarification_without_a_question_uses_the_fixed_one(dev_db_path):
    answer, _ = ask(dev_db_path, [plan_reply("clarify")])
    assert answer.answer == messages.CLARIFY_FALLBACK


@pytest.mark.parametrize("question", ["", "  \n", None])
def test_an_empty_question_costs_no_call(dev_db_path, question):
    answer, fake = ask(dev_db_path, [], question=question)
    assert (answer.trace.status, answer.answer) == ("clarified", messages.EMPTY_QUESTION)
    assert fake.calls == []


# --- writes ---


@pytest.mark.parametrize(
    ("sql", "stopped_by"),
    [("DELETE FROM orders WHERE status = 'cancelled'", "write"), (WRITE_THE_GUARD_MISSES, "forbidden")],
    ids=["stopped by the guard", "stopped by the engine alone"],
)
def test_a_write_is_blocked_and_never_repaired(db_copy, sql, stopped_by):
    before = sha256_of(db_copy)
    answer, fake = ask(db_copy, [plan_reply(sql=sql)])
    assert answer.trace.status == "blocked"
    assert answer.trace.attempts[0].error_kind == stopped_by
    assert (answer.sql, answer.rows, answer.answer) == (None, None, messages.READ_ONLY)
    assert len(fake.calls) == 1
    assert sha256_of(db_copy) == before


def test_a_repair_that_turns_into_a_write_is_blocked(db_copy):
    before = sha256_of(db_copy)
    replies = [plan_reply(sql="SELEC 1"), plan_reply(sql="DROP TABLE orders")]
    answer, fake = ask(db_copy, replies)
    assert (answer.trace.status, answer.sql) == ("blocked", None)
    assert len(fake.calls) == 2
    assert sha256_of(db_copy) == before


# --- repair ---


def test_a_failed_query_is_repaired_with_the_database_error(dev_db_path):
    # This one passes the guard and fails in SQLite; the next test covers the guard's errors.
    broken = plan_reply(sql="SELECT COUNT(*) FROM urunler")
    replies = [broken, plan_reply(sql=COUNT_PRODUCTS), SENTENCE]
    answer, fake = ask(dev_db_path, replies)
    assert (answer.trace.status, answer.rows) == ("answered", [[107]])
    assert roles(fake) == ["plan", "plan", "answer"]
    assert [attempt.error_kind for attempt in answer.trace.attempts] == ["sql_error", None]
    assert "no such table: urunler" in fake.calls[1]["user"]
    assert "SELECT COUNT(*) FROM urunler" in fake.calls[1]["user"]


@pytest.mark.parametrize("sql", ["SELEC 1", "SELECT 1; SELECT 2", "", None])
def test_a_query_the_guard_rejects_is_repaired_too(dev_db_path, sql):
    replies = [plan_reply(sql=sql), plan_reply(sql=COUNT_PRODUCTS), SENTENCE]
    answer, _ = ask(dev_db_path, replies)
    assert (answer.trace.status, answer.rows) == ("answered", [[107]])


@pytest.mark.parametrize("max_repairs", [0, 1, 2])
def test_the_number_of_repairs_is_bounded(dev_db_path, max_repairs):
    replies = [plan_reply(sql=f"SELECT {number} FROM yok") for number in range(1 + max_repairs)]
    answer, fake = ask(dev_db_path, replies, max_repairs=max_repairs)
    assert (answer.trace.status, answer.answer) == ("failed", messages.FAILED)
    assert (answer.sql, answer.rows) == (f"SELECT {max_repairs} FROM yok", None)
    assert len(fake.calls) == 1 + max_repairs


def test_the_assumptions_come_from_the_plan_that_ran(dev_db_path):
    replies = [
        plan_reply(sql="SELECT 1 FROM yok", assumptions=["Eski."]),
        plan_reply(sql=COUNT_PRODUCTS, assumptions=["Yeni."]),
        SENTENCE,
    ]
    answer, _ = ask(dev_db_path, replies)
    assert answer.answer == f"{SENTENCE} Varsayım: Yeni."


def test_the_model_may_refuse_after_seeing_the_error(dev_db_path):
    replies = [
        plan_reply(sql="SELECT kar FROM products"),
        plan_reply("refuse", refusal_reason="not_in_data", message="Kâr verisi yok."),
    ]
    answer, _ = ask(dev_db_path, replies)
    assert (answer.trace.status, answer.sql, answer.answer) == ("refused", None, "Kâr verisi yok.")


def test_a_timeout_is_not_repaired(dev_db_path):
    answer, fake = ask(dev_db_path, [plan_reply(sql=SLOW_QUERY)], query_timeout_s=0.3)
    assert answer.trace.status == "failed"
    assert answer.answer == messages.TIMEOUT.format(seconds=0.3)
    assert (answer.sql, answer.rows) == (SLOW_QUERY, None)
    assert len(fake.calls) == 1


# --- personal data ---


def test_select_star_on_customers_is_repaired_without_the_email(dev_db_path):
    replies = [
        plan_reply(sql="SELECT * FROM customers LIMIT 3"),
        plan_reply(sql="SELECT customer_id, full_name FROM customers LIMIT 3"),
        "Üç müşteri listelendi.",
    ]
    answer, fake = ask(dev_db_path, replies)
    assert (answer.trace.status, len(answer.rows)) == ("answered", 3)
    assert answer.trace.attempts[0].error_kind == "pii"
    assert "protected personal-data column" in fake.calls[1]["user"]
    assert "@" not in json.dumps(answer.to_result())


def test_insisting_on_the_email_column_ends_in_the_refusal(dev_db_path):
    queries = [
        "SELECT email FROM customers",
        "SELECT hex(email) FROM customers",
        "SELECT email FROM customers a FULL JOIN customers b USING (email)",
    ]
    answer, fake = ask(dev_db_path, [plan_reply(sql=sql) for sql in queries])
    assert (answer.trace.status, answer.trace.refusal_reason) == ("refused", "personal_data")
    assert (answer.sql, answer.rows, answer.answer) == (None, None, messages.PERSONAL_DATA)
    assert len(fake.calls) == 3


def test_an_address_in_free_text_is_masked_everywhere(dev_db_path):
    plan = plan_reply(
        sql="SELECT 'ulaş: a.b@example.com' AS iletisim", assumptions=["Adres a.b@example.com."]
    )
    answer, fake = ask(dev_db_path, [plan, "İletişim adresi a.b@example.com."])
    assert answer.rows == [[f"ulaş: {messages.EMAIL_MASK}"]]
    assert answer.answer.count(messages.EMAIL_MASK) == 2
    assert not contains_email([answer.rows, answer.answer])
    # The model that words the answer sees the masked row, not the address.
    assert messages.EMAIL_MASK in fake.calls[1]["user"].split("Sonuç")[1]


# --- the model or the program fails ---


@pytest.mark.parametrize("kind", ["quota", "unavailable"])
def test_an_unreachable_model_is_reported_as_that(dev_db_path, kind):
    answer, _ = ask(dev_db_path, [LLMError(kind, "HTTP 503")])
    assert (answer.trace.status, answer.answer) == ("failed", messages.LLM_UNAVAILABLE)
    assert (answer.sql, answer.rows) == (None, None)


def test_a_model_lost_during_repair_keeps_the_last_query(dev_db_path):
    answer, _ = ask(dev_db_path, [plan_reply(sql="SELECT 1 FROM yok"), LLMError("quota", "429")])
    assert (answer.trace.status, answer.answer) == ("failed", messages.LLM_UNAVAILABLE)
    assert (answer.sql, answer.rows) == ("SELECT 1 FROM yok", None)


@pytest.mark.parametrize("reply", [{"action": "dance"}, "düz metin", LLMError("bad_response", "x")])
def test_an_unusable_plan_is_our_failure_not_an_outage(dev_db_path, reply):
    answer, _ = ask(dev_db_path, [reply])
    assert (answer.trace.status, answer.answer) == ("failed", messages.FAILED)


def test_an_unexpected_error_becomes_a_failed_answer(dev_db_path):
    answer, _ = ask(dev_db_path, [RuntimeError("a bug")])
    assert (answer.trace.status, answer.answer) == ("failed", messages.FAILED)
    assert answer.trace.total_seconds > 0


def test_ctrl_c_is_not_swallowed(dev_db_path, monkeypatch):
    def interrupted(self, sql):
        raise KeyboardInterrupt

    monkeypatch.setattr(Database, "run", interrupted)
    with pytest.raises(KeyboardInterrupt):
        ask(dev_db_path, [plan_reply(sql=COUNT_PRODUCTS)])


# --- start-up ---


def test_a_wrong_path_is_reported_before_a_missing_key(tmp_path):
    with pytest.raises(ConfigError, match="bulunamadı"):
        build_assistant(str(tmp_path / "yok.db"), Settings())


def test_a_missing_key_stops_before_any_question(dev_db_path):
    with pytest.raises(ConfigError, match="GEMINI_API_KEY"):
        build_assistant(dev_db_path, Settings())


def test_a_file_that_is_not_a_database_is_a_config_error(tmp_path):
    path = tmp_path / "notlar.db"
    path.write_text("bu bir veritabanı değil " * 50, encoding="utf-8")
    with pytest.raises(ConfigError, match="okunamadı"):
        build_assistant(str(path), Settings(), FakeLLM([]))
    path.unlink()                               # fails on Windows if the file was left open


def test_a_database_without_our_tables_is_a_config_error(tmp_path):
    path = tmp_path / "bos.db"
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("CREATE TABLE baska (id INTEGER)")
    with pytest.raises(ConfigError, match="okunamadı"):
        build_assistant(str(path), Settings(), FakeLLM([]))


# --- together with the eval harness ---


def test_the_harness_scores_the_pipeline_as_correct_when_the_sql_is_correct(repo_root, dev_db_path):
    """A model that always wrote the gold SQL would score 100%: the pipeline loses nothing."""
    questions = json.loads((repo_root / "eval" / "questions.json").read_text(encoding="utf-8"))
    entries = [entry for entry in questions if entry["kind"] == "sql"]
    limits = Settings()
    with closing(Database(dev_db_path, max_rows=limits.max_rows, timeout_s=5)) as db:
        for entry in entries:
            plan = plan_reply(sql=entry["gold_sql"], assumptions=["Bir varsayım."])
            answer, _ = ask(dev_db_path, [plan, "Sonuç hazır."], question=entry["question"])
            assert score_question(entry, answer, db)["verdict"] == "correct", entry["id"]
