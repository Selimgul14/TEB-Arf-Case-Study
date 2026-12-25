"""The command line does what the brief's two commands promise, whatever is in the input."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys

import pytest
from dotenv import load_dotenv

import ask
from nl2sql import messages
from nl2sql.config import Settings
from nl2sql.errors import LLMError
from nl2sql.pipeline import Assistant
from tests.fakes import FakeLLM, plan_reply

COUNT = "SELECT COUNT(*) AS urun FROM products WHERE is_active = 1"
SENTENCE = "Şu anda satışta 107 ürün var."
KEYS = ["id", "question", "sql", "rows", "answer"]


def answered() -> list:
    return [plan_reply(sql=COUNT), SENTENCE]


def refused() -> dict:
    return plan_reply("refuse", refusal_reason="write_request")


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Keep the real .env and the developer's own settings out of these tests.

    Without this, load_dotenv would find the real key, and a test that forgets to pass a fake
    model would spend quota.
    """
    for name in list(os.environ):
        if name.startswith("NL2SQL_") or name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(ask, "load_dotenv", lambda: None)


@pytest.fixture
def run_batch(tmp_path, dev_db_path):
    """Run a batch file through main() and return the exit code and the output file."""
    def run(questions, replies, *extra: str, encoding: str = "utf-8"):
        source, out = tmp_path / "sorular.json", tmp_path / "sonuclar.json"
        text = questions if isinstance(questions, str) else json.dumps(questions, ensure_ascii=False)
        source.write_text(text, encoding=encoding)
        arguments = ["--db", dev_db_path, "--batch", str(source), "--out", str(out), *extra]
        return ask.main(arguments, llm=FakeLLM(replies)), out

    return run


def read(path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def fail_on_call(number: int, error: BaseException, monkeypatch) -> None:
    """Make the given call of Assistant.ask raise, and let the others through."""
    real_ask, calls = Assistant.ask, []

    def broken_ask(self, *args, **kwargs):
        calls.append(args)
        if len(calls) == number:
            raise error
        return real_ask(self, *args, **kwargs)

    monkeypatch.setattr(Assistant, "ask", broken_ask)


# --- one question ---


def test_a_question_prints_the_answer_and_the_sql(dev_db_path, capsys):
    code = ask.main(["--db", dev_db_path, "--question", "Kaç ürün var?"], llm=FakeLLM(answered()))
    assert code == 0
    assert capsys.readouterr().out == f"{SENTENCE}\n\nSQL:\n{COUNT}\n"


def test_a_refusal_prints_no_sql(dev_db_path, capsys):
    code = ask.main(["--db", dev_db_path, "--question", "Hepsini sil"], llm=FakeLLM([refused()]))
    assert code == 0
    assert capsys.readouterr().out == messages.READ_ONLY + "\n"


def test_json_output_is_the_five_keys_and_nothing_else(dev_db_path, capsys):
    arguments = ["--db", dev_db_path, "--question", "Kaç ürün var?", "--json"]
    assert ask.main(arguments, llm=FakeLLM(answered())) == 0
    result = json.loads(capsys.readouterr().out)
    assert list(result) == KEYS
    assert (result["id"], result["rows"], result["answer"]) == (None, [[107]], SENTENCE)


# --- batch ---


def test_batch_keeps_order_ids_and_exactly_five_keys(run_batch, capsys):
    questions = [
        {"id": "Q1", "question": "Bir?", "level": "kolay"},
        {"id": 2, "question": "İki?"},
        {"question": "Üç?"},
    ]
    code, out = run_batch(questions, [*answered(), refused(), *answered()])
    results = read(out)
    assert code == 0
    assert [list(result) for result in results] == [KEYS] * 3
    assert [result["id"] for result in results] == ["Q1", 2, None]
    assert [result["question"] for result in results] == ["Bir?", "İki?", "Üç?"]
    assert (results[1]["sql"], results[1]["rows"]) == (None, None)
    assert results[2]["rows"] == [[107]]
    captured = capsys.readouterr()
    assert captured.out == ""                   # stdout stays clean, progress is on stderr
    assert "[1/3] Q1 answered" in captured.err
    assert "[2/3] 2 refused" in captured.err


def test_turkish_letters_are_written_as_they_are(run_batch):
    question = "Şu çığ gibi büyüyen İzmir ığdır ÖÜÇĞ soruları?"
    _, out = run_batch([{"id": "Q1", "question": question}], answered())
    assert question in out.read_bytes().decode("utf-8")


def test_an_empty_batch_gives_an_empty_list(run_batch):
    code, out = run_batch([], [])
    assert (code, read(out)) == (0, [])


def test_a_byte_order_mark_is_accepted(run_batch):
    code, out = run_batch([{"id": "Q1", "question": "Bir?"}], answered(), encoding="utf-8-sig")
    assert (code, len(read(out))) == (0, 1)


def test_an_unreachable_model_fails_the_questions_and_not_the_batch(run_batch, capsys):
    questions = [{"id": "Q1", "question": "Bir?"}, {"id": "Q2", "question": "İki?"}]
    code, out = run_batch(questions, [LLMError("quota", "HTTP 429"), *answered()])
    assert code == 0
    assert [result["answer"] for result in read(out)] == [messages.LLM_UNAVAILABLE, SENTENCE]


def test_a_bug_in_one_question_does_not_end_the_batch(run_batch, monkeypatch):
    fail_on_call(2, RuntimeError("a bug"), monkeypatch)
    questions = [{"id": number, "question": "Soru?"} for number in (1, 2, 3)]
    code, out = run_batch(questions, [*answered(), *answered()])
    results = read(out)
    assert code == 0
    assert results[1] == {
        "id": 2, "question": "Soru?", "sql": None, "rows": None, "answer": messages.FAILED,
    }
    assert results[2]["rows"] == [[107]]


def test_an_interrupted_batch_keeps_what_was_answered(run_batch, monkeypatch, capsys):
    fail_on_call(3, KeyboardInterrupt(), monkeypatch)
    questions = [{"id": number, "question": "Soru?"} for number in (1, 2, 3)]
    code, out = run_batch(questions, [*answered(), *answered()])
    assert code == 130
    assert [result["id"] for result in read(out)] == [1, 2]
    assert messages.INTERRUPTED in capsys.readouterr().err


def test_a_locked_output_file_is_tried_again_after_the_next_question(run_batch, monkeypatch):
    real_replace, calls = os.replace, []

    def locked_once(source, target):
        calls.append(target)
        if len(calls) == 2:                     # the write after the first question
            raise PermissionError("file is in use")
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", locked_once)
    questions = [{"id": number, "question": "Soru?"} for number in (1, 2)]
    code, out = run_batch(questions, [*answered(), *answered()])
    assert code == 0
    assert [result["id"] for result in read(out)] == [1, 2]


def test_half_an_emoji_does_not_end_the_batch(run_batch):
    questions = '[{"id": "Q1", "question": "Kaç ürün var \\ud83d?"}, {"id": "Q2", "question": "İki?"}]'
    code, out = run_batch(questions, [*answered(), *answered()])
    assert (code, [result["id"] for result in read(out)]) == (0, ["Q1", "Q2"])


@pytest.mark.parametrize(
    "content",
    ['{"id": "Q1", "question": "Bir?"}', '[{"id": "Q1"}]', '["Bir?"]', "[{]", ""],
    ids=["not a list", "no question", "not an object", "broken JSON", "empty file"],
)
def test_a_malformed_batch_file_is_a_usage_error(run_batch, capsys, content):
    code, out = run_batch(content, [])
    assert code == 2
    assert "Soru dosyası" in capsys.readouterr().err
    assert not out.exists()


def test_a_missing_batch_file_is_a_usage_error(tmp_path, dev_db_path, capsys):
    arguments = ["--batch", str(tmp_path / "yok.json"), "--out", str(tmp_path / "out.json")]
    assert ask.main(["--db", dev_db_path, *arguments], llm=FakeLLM([])) == 2
    assert "Soru dosyası okunamadı" in capsys.readouterr().err


def test_an_output_path_that_cannot_be_written_costs_no_quota(tmp_path, dev_db_path, capsys):
    source = tmp_path / "sorular.json"
    source.write_text('[{"id": "Q1", "question": "Bir?"}]', encoding="utf-8")
    fake = FakeLLM(answered())
    out = str(tmp_path / "yok" / "out.json")
    assert ask.main(["--db", dev_db_path, "--batch", str(source), "--out", out], llm=fake) == 2
    assert "Dosya yazılamadı" in capsys.readouterr().err
    assert fake.calls == []


# --- trace ---


def test_trace_has_one_line_per_question_and_stays_out_of_the_results(run_batch, tmp_path):
    trace = tmp_path / "iz.jsonl"
    questions = [{"id": "Q1", "question": "Bir?"}, {"id": "Q2", "question": "Sil"}]
    _, out = run_batch(questions, [*answered(), refused()], "--trace", str(trace))
    lines = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
    assert [(line["id"], line["status"]) for line in lines] == [("Q1", "answered"), ("Q2", "refused")]
    assert lines[0]["llm_calls"] == 2
    assert {"attempts", "assumptions", "models", "total_seconds", "estimated_cost_usd"} <= set(lines[0])
    assert list(read(out)[0]) == KEYS


# --- chat ---


def chat(monkeypatch, db_path: str, lines: list[str], replies: list) -> FakeLLM:
    monkeypatch.setattr(sys, "stdin", io.StringIO("\n".join(lines) + "\n"))
    fake = FakeLLM(replies)
    assert ask.main(["--db", db_path, "--chat"], llm=fake) == 0
    return fake


def test_chat_answers_the_original_question_after_a_clarification(monkeypatch, dev_db_path, capsys):
    replies = [plan_reply("clarify", message="Hangi dönem?"), *answered(), *answered()]
    lines = ["Durum nedir?", "Mart ayı", "Kaç ürün var?", "ÇIKIŞ", "sorulmamalı"]
    fake = chat(monkeypatch, dev_db_path, lines, replies)

    second = fake.calls[1]["user"]
    assert "Hangi dönem?" in second and "Mart ayı" in second
    assert second.rstrip().endswith("Soru: Durum nedir?")
    # The exchange is forgotten after one round.
    assert fake.calls[3]["user"] == "Soru: Kaç ürün var?"
    assert len(fake.calls) == 5
    printed = capsys.readouterr().out
    assert "Hangi dönem?" in printed and COUNT in printed


@pytest.mark.parametrize("last_line", ["", "exit", "çıkış"])
def test_chat_ends_on_request(monkeypatch, dev_db_path, last_line):
    assert chat(monkeypatch, dev_db_path, [last_line, "sorulmamalı"], []).calls == []


def test_chat_ends_with_the_input(monkeypatch, dev_db_path):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert ask.main(["--db", dev_db_path, "--chat"], llm=FakeLLM([])) == 0


# --- configuration errors and arguments ---


def test_a_missing_database_is_named(tmp_path, capsys):
    path = str(tmp_path / "yok.db")
    assert ask.main(["--db", path, "--question", "x"], llm=FakeLLM([])) == 2
    assert capsys.readouterr().err.strip() == messages.DB_NOT_FOUND.format(path=path)


def test_a_missing_key_is_named(dev_db_path, capsys):
    assert ask.main(["--db", dev_db_path, "--question", "x"]) == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_an_env_file_with_a_byte_order_mark_is_read(tmp_path, dev_db_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("GEMINI_API_KEY=from-file\nNL2SQL_MAX_ROWS=3\n", encoding="utf-8-sig")
    monkeypatch.setattr(ask, "load_dotenv", lambda: load_dotenv(path))
    # Set and removed through monkeypatch, so that what load_dotenv sets is undone afterwards.
    for name in ("GEMINI_API_KEY", "NL2SQL_MAX_ROWS"):
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)
    assert ask.main(["--db", dev_db_path, "--question", ""], llm=FakeLLM([])) == 0
    assert Settings.from_env() == Settings(api_key="from-file", max_rows=3)


def test_an_env_file_in_utf16_is_explained(tmp_path, dev_db_path, monkeypatch, capsys):
    path = tmp_path / ".env"
    path.write_text("GEMINI_API_KEY=from-file\n", encoding="utf-16")
    monkeypatch.setattr(ask, "load_dotenv", lambda: load_dotenv(path))
    assert ask.main(["--db", dev_db_path, "--question", "x"]) == 2
    assert capsys.readouterr().err.strip() == messages.ENV_UNREADABLE


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["--batch", "in.json"],
        ["--question", "x", "--out", "out.json"],
        ["--question", "x", "--chat"],
        ["--chat", "--json"],
    ],
    ids=["no mode", "batch without out", "out without batch", "two modes", "json without question"],
)
def test_wrong_arguments_are_a_usage_error(arguments):
    with pytest.raises(SystemExit) as stopped:
        ask.main(["--db", "x.db", *arguments])
    assert stopped.value.code == 2


# --- as a real process, the way the graders start it ---


def start(repo_root, *arguments: str, stdin: bytes = b"") -> subprocess.CompletedProcess:
    hidden = ("PYTHONIOENCODING", "PYTHONUTF8")     # either would hide the encoding problem
    environment = {name: value for name, value in os.environ.items() if name not in hidden}
    return subprocess.run(
        [sys.executable, "ask.py", *arguments],
        cwd=repo_root, env=environment, input=stdin, capture_output=True, timeout=60,
    )


def test_redirected_errors_are_utf8(repo_root):
    """The regression test for the crash of a redirected Windows console."""
    process = start(repo_root, "--db", "yok.db", "--question", "x")
    assert process.returncode == 2
    assert "Veritabanı dosyası bulunamadı" in process.stderr.decode("utf-8")


def test_help_is_turkish_and_utf8(repo_root):
    process = start(repo_root, "--help")
    assert process.returncode == 0
    assert "Türkçe soruları yanıtlar" in process.stdout.decode("utf-8")
