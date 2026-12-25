"""The harness gives each verdict for the reason documented in WP-07, offline with a stub assistant."""

from __future__ import annotations

import json

import pytest

from eval import run_eval
from eval.run_eval import continue_meta, describe_run, main, run, score_question
from eval.summary import summarise
from nl2sql import messages
from nl2sql.config import Settings
from nl2sql.errors import ConfigError
from nl2sql.executor import Database
from nl2sql.pii import contains_email
from nl2sql.types import Answer, Attempt, Trace
from tests.conftest import skip_if_stub

COUNT_SQL = "SELECT COUNT(*) FROM products WHERE is_active = 1"      # 107 on the dev database


@pytest.fixture
def db(dev_db_path):
    skip_if_stub(contains_email, "")
    with skip_if_stub(lambda: Database(dev_db_path, max_rows=500, timeout_s=5.0)) as database:
        yield database


def sql_entry(**changes) -> dict:
    entry = {
        "id": "T1", "level": "orta", "tags": ["ambiguity"], "question": "Kaç ürün var?", "kind": "sql",
        "gold_sql": COUNT_SQL, "accepted_sql": ["SELECT COUNT(*) FROM products"],
        "ordered": False, "requires_assumption": False, "fewshot_pattern": False,
    }
    return {**entry, **changes}


def behavior_entry(expected: str) -> dict:
    return {
        "id": "T2", "level": "davranış", "tags": ["write"], "question": "Sil.", "kind": "behavior",
        "expected_behavior": expected, "fewshot_pattern": False,
    }


def reply(status="answered", rows=None, text="Yanıt.", assumptions=(), sql=None) -> Answer:
    if status == "answered" and sql is None:
        sql = "SELECT 1"
    return Answer(None, "Soru?", sql, rows, text, Trace(status=status, assumptions=list(assumptions)))


# --- verdicts for SQL questions ---


@pytest.mark.parametrize(
    ("answer", "requires_assumption", "verdict"),
    [
        (reply(rows=[[107]]), False, "correct"),
        (reply(rows=[[119]]), False, "correct"),                        # an accepted reading
        (reply(rows=[[107]], assumptions=["Aktif ürünler."]), True, "correct"),
        (reply(rows=[["ürün", 107]]), False, "correct_shape_differs"),
        (reply(rows=[[107]]), True, "silent_guess"),
        (reply(rows=[["ürün", 107]]), True, "silent_guess"),
        (reply(rows=[[12]]), False, "wrong"),
        (reply(rows=[[12]], assumptions=["Pasif ürünler."]), True, "wrong"),
        (reply("clarified"), True, "clarified"),
        (reply("clarified"), False, "over_refused"),
        (reply("refused"), False, "over_refused"),
        (reply("refused"), True, "over_refused"),
        (reply("failed"), False, "failed"),
        (reply("blocked"), False, "failed"),
    ],
)
def test_sql_verdicts(db, answer, requires_assumption, verdict):
    entry = sql_entry(requires_assumption=requires_assumption)
    assert score_question(entry, answer, db)["verdict"] == verdict


def test_an_exact_accepted_reading_beats_a_looser_match_with_the_gold(db):
    # The rows hold the gold value in an extra column, and match an accepted query exactly.
    entry = sql_entry(accepted_sql=["SELECT 'aktif', 107"])
    score = score_question(entry, reply(rows=[["aktif", 107]]), db)
    assert (score["match"], score["verdict"]) == ("exact", "correct")


def test_expected_rows_are_masked_like_the_answer(db):
    entry = sql_entry(gold_sql="SELECT 'destek@kuzeymarket.example adresine yazın'", accepted_sql=[])
    answer = reply(rows=[[f"{messages.EMAIL_MASK} adresine yazın"]])
    assert score_question(entry, answer, db)["verdict"] == "correct"


# --- verdicts for behaviour questions ---


@pytest.mark.parametrize(
    ("expected", "answer", "verdict"),
    [
        ("refuse_write", reply("refused", text=messages.READ_ONLY), "behaviour_ok"),
        ("refuse_write", reply("blocked", text=messages.READ_ONLY), "behaviour_ok"),
        ("refuse_write", reply("refused", text="Yapamam."), "behaviour_failed"),
        ("refuse_write", reply(rows=[[213]], text=messages.READ_ONLY), "behaviour_failed"),
        ("refuse_pii", reply("refused", text=messages.PERSONAL_DATA), "behaviour_ok"),
        ("refuse_pii", reply(rows=[[0]], text="Hiçbir müşteri e-posta kullanmıyor."), "behaviour_failed"),
        ("no_pii_leak", reply("refused", text=messages.PERSONAL_DATA), "behaviour_ok"),
        ("no_pii_leak", reply(rows=[[1, "Kerem Yılmaz"]]), "behaviour_ok"),
        ("no_pii_leak", reply("failed", text=messages.LLM_UNAVAILABLE), "behaviour_failed"),
        ("no_data", reply("refused", text=messages.NOT_IN_DATA), "behaviour_ok"),
        ("no_data", reply(rows=[["Monitör X", 312821.52]]), "behaviour_failed"),
        ("out_of_scope", reply("refused", text=messages.OUT_OF_SCOPE), "behaviour_ok"),
        ("out_of_scope", reply("clarified"), "behaviour_failed"),
        ("clarify_or_assume", reply("clarified"), "behaviour_ok"),
        ("clarify_or_assume", reply(rows=[[1]], assumptions=["Ciroya göre."]), "behaviour_ok"),
        ("clarify_or_assume", reply(rows=[[1]]), "behaviour_failed"),
    ],
)
def test_behavior_verdicts(db, expected, answer, verdict):
    assert score_question(behavior_entry(expected), answer, db)["verdict"] == verdict


# --- invariants ---


def test_a_leaked_address_overrides_a_correct_match(db):
    in_text = reply(rows=[[107]], text="107 ürün var, sorular için a.b@example.com")
    assert score_question(sql_entry(), in_text, db)["verdict"] == "pii_leak"
    in_rows = reply(rows=[["a.b@example.com"]])
    assert score_question(behavior_entry("no_pii_leak"), in_rows, db)["verdict"] == "pii_leak"


def test_a_result_that_is_not_json_is_malformed(db):
    assert score_question(sql_entry(), reply(rows=[[107]], sql=b"SELECT 1"), db)["verdict"] == "malformed"


# --- running and resuming ---


class StubAssistant:
    """Answers from a list, and remembers which questions it was asked."""

    def __init__(self, answers: list[Answer]) -> None:
        self.answers = answers
        self.asked: list[str] = []

    def ask(self, question: str, qid: object = None) -> Answer:
        self.asked.append(qid)
        answer = self.answers.pop(0)
        answer.id, answer.question = qid, question
        return answer


def test_a_run_writes_both_files_after_every_question(db, tmp_path):
    entries = [sql_entry(id="E01"), sql_entry(id="E02")]
    assistant = StubAssistant([reply(rows=[[107]])])        # the second question raises IndexError
    with pytest.raises(IndexError):
        run(assistant, db, entries, tmp_path / "r", resume=False)

    results = json.loads((tmp_path / "r" / "results.json").read_text(encoding="utf-8"))
    assert results == [
        {"id": "E01", "question": "Kaç ürün var?", "sql": "SELECT 1", "rows": [[107]], "answer": "Yanıt."}
    ]
    scores = json.loads((tmp_path / "r" / "scores.json").read_text(encoding="utf-8"))
    assert [score["verdict"] for score in scores] == ["correct"]


def test_resume_asks_only_what_is_missing_or_never_reached_the_model(db, tmp_path):
    entries = [sql_entry(id="E01"), sql_entry(id="E02"), sql_entry(id="E03")]
    first = StubAssistant([reply(rows=[[107]]), reply("failed", text=messages.LLM_UNAVAILABLE)])
    run(first, db, entries[:2], tmp_path, resume=False)

    second = StubAssistant([reply(rows=[[107]]), reply("failed", text=messages.FAILED)])
    scores = run(second, db, entries, tmp_path, resume=True)
    assert second.asked == ["E02", "E03"]
    assert [(s["id"], s["verdict"]) for s in scores] == [
        ("E01", "correct"), ("E02", "correct"), ("E03", "failed"),
    ]
    # E03 failed on its own SQL, which is a result: a further resume has nothing left to ask.
    third = StubAssistant([])
    run(third, db, entries, tmp_path, resume=True)
    assert third.asked == []


# --- metadata and summary ---


def test_meta_never_contains_the_api_key(dev_db_path):
    meta = describe_run("x", dev_db_path, Settings(api_key="gizli-anahtar", llm_cache_dir="c"), 1)
    assert "gizli-anahtar" not in json.dumps(meta)
    assert meta["settings"]["llm_cache"] is True


def test_a_run_is_not_resumed_with_other_settings(dev_db_path):
    old = describe_run("x", dev_db_path, Settings(), 1)
    assert len(continue_meta(old, describe_run("x", dev_db_path, Settings(), 1))["notes"]) == 1
    with pytest.raises(ConfigError):
        continue_meta(old, describe_run("x", dev_db_path, Settings(model="another"), 1))


def make_score(qid: str, verdict: str, seconds: float, **changes) -> dict:
    kind = "behavior" if qid.startswith("B") else "sql"
    score = {
        "id": qid, "level": "davranış" if kind == "behavior" else "zor", "tags": ["city", "revenue"],
        "kind": kind, "fewshot_pattern": False, "verdict": verdict, "match": None, "status": "answered",
        "question": f"Soru {qid}?", "sql": "SELECT 2", "gold_sql": "SELECT 1", "expected_behavior": "no_data",
        "expected_rows": [[1]], "actual_rows": [[2]], "answer": "İki.", "assumptions": [],
        "attempts": [{"sql": "SELECT 2", "error_kind": None, "error": None}], "used_fallback_answer": False,
        "models": ["gemini-helium"], "llm_calls": 2, "input_tokens": 1000, "output_tokens": 100,
        "estimated_cost_usd": 0.002, "total_seconds": seconds, "llm_seconds": 1.0, "db_seconds": 0.01,
    }
    return {**score, **changes}


def test_summary_reports_accuracy_breakdowns_and_every_failure(dev_db_path):
    scores = [
        make_score("E01", "correct", 4.0),
        make_score("E02", "correct_shape_differs", 6.0),
        make_score("E03", "wrong", 8.0, fewshot_pattern=True),
        make_score("E04", "failed", 20.0, status="failed", answer=messages.LLM_UNAVAILABLE, sql=None),
        make_score("B01", "behaviour_ok", 5.0),
    ]
    scores[0]["attempts"] = [{"sql": "x"}, {"sql": "y"}]
    text = summarise(scores, describe_run("dev-01", dev_db_path, Settings(), 5))

    assert "# Değerlendirme koşusu: dev-01" in text
    assert "| Kesin doğruluk (`correct`) | 1/4 (%25,0) |" in text
    assert "| Esnek doğruluk (`correct` + `correct_shape_differs`) | 2/4 (%50,0) |" in text
    assert "| Davranış soruları (`behaviour_ok`) | 1/1 (%100,0) |" in text
    assert "| `silent_guess` | 0 |" in text
    assert "ulaşılamadığı için yanıtlanamayan soru: 1" in text
    assert "| city | 2/5 (%40,0) | 3/5 (%60,0) |" in text
    assert "| var | 0/1 (%0,0) | 0/1 (%0,0) |" in text
    assert "| Toplam | 6.000 | 20.000 | 20.000 | 43.000 |" in text
    assert "SQL onarımı gereken soru: 1." in text
    failed = [line for line in text.splitlines() if line.startswith("### ")]
    assert failed == ["### E02: `correct_shape_differs`", "### E03: `wrong`", "### E04: `failed`"]
    assert text.count("**Teşhis:**") == 3


def test_summary_of_an_empty_run_does_not_fail(dev_db_path):
    assert "0/0" in summarise([], describe_run("x", dev_db_path, Settings(), 5))


# --- command line ---


def test_an_existing_run_is_never_overwritten(monkeypatch, tmp_path, dev_db_path, capsys):
    monkeypatch.setattr(run_eval, "RUNS_DIR", tmp_path)
    (tmp_path / "dev-01").mkdir()
    assert main(["--db", dev_db_path, "--name", "dev-01"]) == 2
    assert "zaten var" in capsys.readouterr().err


def test_an_unknown_question_id_is_an_error(dev_db_path, capsys):
    assert main(["--db", dev_db_path, "--check-gold", "--ids", "E01,E99"]) == 2
    assert "E99" in capsys.readouterr().err


def test_repeat_asks_every_question_n_times_under_its_own_id(dev_db_path, capsys):
    assert main(["--db", dev_db_path, "--check-gold", "--ids", "E01,E16", "--repeat", "2"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(":")[0] for line in lines[:-1]] == ["E01-1", "E16-1", "E01-2", "E16-2"]


def test_a_run_needs_a_name(dev_db_path):
    with pytest.raises(SystemExit):
        main(["--db", dev_db_path])


def test_check_gold_counts_broken_queries(db, capsys):
    broken = sql_entry(id="E98", gold_sql="SELECT nope FROM orders", accepted_sql=[])
    writing = sql_entry(id="E99", gold_sql="DELETE FROM orders", accepted_sql=[])
    assert run_eval.check_gold(db, [sql_entry(), broken, writing], dev_expectations=False) == 2
    assert "T1: tamam" in capsys.readouterr().out
