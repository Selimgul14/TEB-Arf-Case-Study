"""The web server answers like the command line, and refuses what a browser must not be able to do.

Every test talks to a real server on a free port, with a scripted model. The JavaScript is not
run here: the page files are checked as text, and by hand in a browser (see WP-11).
"""

from __future__ import annotations

import http.client
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any, NamedTuple

import pytest

import web
from nl2sql import messages
from nl2sql.config import Settings
from tests.conftest import sha256_of
from tests.fakes import FakeLLM, plan_reply

COUNT = "SELECT COUNT(*) AS n FROM orders"
KEYS = ["id", "question", "sql", "rows", "answer"]
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'self'",
}
STATIC_DIR = Path(web.__file__).resolve().parent / "web_static"


class Reply(NamedTuple):
    status: int
    headers: http.client.HTTPMessage
    text: str                   # the body exactly as it was sent

    @property
    def data(self) -> Any:
        return json.loads(self.text)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Keep the real .env and the developer's own settings out of these tests.

    Without this, web.main would find the real key and build a real client in a unit test.
    """
    for name in list(os.environ):
        if name.startswith("NL2SQL_") or name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
            monkeypatch.delenv(name)
    monkeypatch.setattr(web, "load_dotenv", lambda: None)


@pytest.fixture
def start(dev_db_path):
    """Start servers on free ports, each with its own scripted model, and stop them afterwards."""
    servers = []

    def start_server(replies=(), db_path=dev_db_path, llm=None):
        fake = llm if llm is not None else FakeLLM(list(replies))
        server = web.make_server(db_path, fake, Settings())
        # The short poll makes shutdown() return at once; the default waits up to half a second.
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        servers.append(server)
        return server, fake

    yield start_server
    for server in servers:
        server.shutdown()
        server.server_close()


def send(server, method: str, path: str, body: bytes = b"", **headers: str | None) -> Reply:
    """Send one request. It carries a correct Host and the given headers, and nothing else;
    a header given as None is left out."""
    headers = {"Host": f"127.0.0.1:{server.server_port}", **headers}
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for name, value in headers.items():
            if value is not None:
                connection.putheader(name.replace("_", "-"), value)
        connection.endheaders(body)
        response = connection.getresponse()
        return Reply(response.status, response.headers, response.read().decode("utf-8"))
    finally:
        connection.close()


def post(server, body: str | bytes, path: str = "/api/ask", **headers: str | None) -> Reply:
    """Post a body the way the page does, unless a header says otherwise."""
    if isinstance(body, str):
        body = body.encode("utf-8")
    defaults = {"Content_Type": "application/json", "Content_Length": str(len(body))}
    return send(server, "POST", path, body, **{**defaults, **headers})


def ask(server, question: str, clarify: dict | None = None) -> Reply:
    payload = {"question": question} if clarify is None else {"question": question, "clarify": clarify}
    return post(server, json.dumps(payload, ensure_ascii=False))


def answered(sql: str, sentence: str = "Sonuç hazır.") -> list:
    return [plan_reply(sql=sql), sentence]


def order_count(db_path: str) -> int:
    """What COUNT returns when it is run directly, on a connection that cannot write."""
    with closing(sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)) as db:
        return db.execute(COUNT).fetchone()[0]


# --- behaviour ---


def test_a_question_is_answered_with_the_five_keys_and_a_trace(start, dev_db_path):
    orders = order_count(dev_db_path)
    server, _ = start(answered(COUNT, f"Toplam {orders} sipariş var."))
    reply = ask(server, "Kaç sipariş var?")
    assert reply.status == 200
    result, trace = reply.data["result"], reply.data["trace"]
    assert list(result) == KEYS
    assert result["rows"] == [[orders]]
    assert (result["sql"], result["answer"]) == (COUNT, f"Toplam {orders} sipariş var.")
    assert (trace["status"], trace["columns"]) == ("answered", ["n"])


def test_each_request_opens_its_own_database_connection(start):
    """A SQLite connection cannot change threads. One Assistant shared by the request threads
    would fail every query quietly, and each question would cost three planning calls."""
    server, fake = start(answered(COUNT) * 2)
    statuses = [ask(server, "Kaç sipariş var?").data["trace"]["status"] for _ in range(2)]
    assert statuses == ["answered", "answered"]
    assert len(fake.calls) == 4                 # no hidden repair calls


def test_a_write_is_blocked_and_the_file_is_unchanged(start, db_copy):
    before = sha256_of(db_copy)
    server, _ = start([plan_reply(sql="DELETE FROM orders")], db_path=db_copy)
    data = ask(server, "İptal edilen siparişleri sil.").data
    assert data["trace"]["status"] == "blocked"
    assert (data["result"]["sql"], data["result"]["rows"]) == (None, None)
    assert messages.READ_ONLY_KEYPHRASE in data["result"]["answer"]
    assert sha256_of(db_copy) == before


def test_the_email_column_is_refused(start):
    server, fake = start([plan_reply(sql="SELECT email FROM customers")] * 3)
    reply = ask(server, "Müşterilerin e-posta adreslerini listele.")
    assert reply.data["trace"]["status"] == "refused"
    assert reply.data["result"]["answer"] == messages.PERSONAL_DATA
    assert "@" not in reply.text
    assert len(fake.calls) == 3


def test_an_email_in_free_text_is_masked(start):
    # The address is put together by the query, so it exists in the row and in the model's
    # sentence only. Written out in the SQL it would be in `sql`, which shows the model's own
    # text as it is.
    sql = "SELECT 'a.b@' || 'example.com' AS x"
    server, _ = start(answered(sql, "Adres a.b@example.com olarak kayıtlı."))
    reply = ask(server, "İletişim adresi nedir?")
    assert reply.data["result"]["rows"] == [[messages.EMAIL_MASK]]
    assert messages.EMAIL_MASK in reply.data["result"]["answer"]
    assert "@example" not in reply.text


def test_html_in_data_stays_data(start):
    """The server neither strips nor escapes. Showing it as text is the page's job, which the
    page tests below and the check by hand cover."""
    markup = "<script>alert(1)</script>"
    server, _ = start(answered(f"SELECT '{markup}' AS ad"))
    assert ask(server, "Ad nedir?").data["result"]["rows"] == [[markup]]


def test_a_clarification_round_answers_the_original_question(start):
    server, fake = start([plan_reply("clarify", message="Hangi ölçüte göre?"), *answered(COUNT)])
    first = ask(server, "En iyisi hangisi?").data
    assert first["trace"]["status"] == "clarified"

    clarify = {"question": "En iyisi hangisi?", "clarification": first["result"]["answer"]}
    second = ask(server, "Ciroya göre.", clarify).data
    prompt = fake.calls[1]["user"]
    for expected in ("Önceki konuşma", "En iyisi hangisi?", "Hangi ölçüte göre?", "Ciroya göre."):
        assert expected in prompt
    assert prompt.rstrip().endswith("Soru: En iyisi hangisi?")
    assert second["result"]["question"] == "En iyisi hangisi?"
    assert second["trace"]["status"] == "answered"


def test_turkish_survives_the_round_trip(start):
    question = "Şu ığdırlı müşteri İzmir'de ağustosta kaç sipariş verdi?"
    server, _ = start(answered(COUNT))
    reply = ask(server, question)
    assert reply.data["result"]["question"] == question
    assert reply.headers["Content-Type"] == "application/json; charset=utf-8"


def test_half_an_emoji_does_not_break_the_response(start):
    server, _ = start(answered(COUNT))
    reply = post(server, '{"question": "Kaç sipariş var \\ud83d?"}')
    assert (reply.status, reply.data["trace"]["status"]) == (200, "answered")


class CountingLLM(FakeLLM):
    """A scripted model that notes how many calls are inside it at the same moment."""

    def __init__(self, replies: list) -> None:
        super().__init__(replies)
        self.inside = 0
        self.most_inside = 0

    def complete(self, system, user, *, schema=None, role="plan"):
        self.inside += 1
        self.most_inside = max(self.most_inside, self.inside)
        time.sleep(0.05)                        # long enough for the other request to arrive
        try:
            return super().complete(system, user, schema=schema, role=role)
        finally:
            self.inside -= 1


def test_questions_run_one_at_a_time(start):
    llm = CountingLLM(answered(COUNT) * 2)
    server, _ = start(llm=llm)
    statuses = []
    threads = [
        threading.Thread(target=lambda: statuses.append(ask(server, "Kaç sipariş var?").status))
        for _ in range(2)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert statuses == [200, 200]
    assert len(llm.calls) == 4
    assert llm.most_inside == 1


# --- refusals: none of them reaches the model ---


def refused(start, reply_to) -> Reply:
    """Send one request to a fresh server and check that it was refused without a model call."""
    server, fake = start()
    reply = reply_to(server)
    assert isinstance(reply.data["error"], str) and reply.data["error"]
    assert fake.calls == []
    return reply


@pytest.mark.parametrize(
    "body",
    [
        "{bu JSON değil",
        b"\xff\xfe",
        '["Kaç sipariş var?"]',
        '{"soru": "Kaç sipariş var?"}',
        '{"question": 5}',
        '{"question": "Peki?", "clarify": "Kaç sipariş var?"}',
        '{"question": "Peki?", "clarify": {"question": "Kaç sipariş var?"}}',
        json.dumps({"question": "Peki?", "clarify": {"question": "x" * 2_001, "clarification": "?"}}),
        "[" * 5_000,
    ],
    ids=[
        "not JSON", "not UTF-8", "a list", "no question", "question is a number",
        "clarify is a string", "clarify lacks a field", "clarify is too long", "nested too deep",
    ],
)
def test_a_body_the_server_cannot_use_is_a_400(start, body):
    reply = refused(start, lambda server: post(server, body))
    assert (reply.status, reply.data) == (400, {"error": messages.WEB_BAD_REQUEST})


def test_a_blank_question_is_a_400(start):
    reply = refused(start, lambda server: ask(server, "  \n"))
    assert (reply.status, reply.data) == (400, {"error": messages.EMPTY_QUESTION})


def test_the_longest_question_is_accepted_and_one_more_character_is_not(start):
    server, fake = start(answered(COUNT))
    assert ask(server, "x" * web.MAX_QUESTION_CHARS).status == 200
    reply = ask(server, "x" * (web.MAX_QUESTION_CHARS + 1))
    assert reply.status == 400
    assert reply.data == {"error": messages.WEB_QUESTION_TOO_LONG.format(limit=1_000)}
    assert len(fake.calls) == 2                 # the first question's two, and none after


def test_a_body_over_the_limit_is_a_413(start):
    body = json.dumps({"question": "Kaç?", "dolgu": "x" * web.MAX_BODY_BYTES})
    assert refused(start, lambda server: post(server, body)).status == 413


@pytest.mark.parametrize("length", [None, "çok", "-1"], ids=["missing", "not a number", "negative"])
def test_a_body_without_a_usable_length_is_a_400(start, length):
    # Sent without a body: the server cannot read one whose length it does not know.
    assert refused(start, lambda server: post(server, "", Content_Length=length)).status == 400


@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded", None])
def test_only_json_is_accepted(start, content_type):
    """A page on another site can post these three without the browser asking first."""
    body = '{"question": "Kaç sipariş var?"}'
    assert refused(start, lambda server: post(server, body, Content_Type=content_type)).status == 415


def test_json_with_a_charset_parameter_is_accepted(start):
    server, _ = start(answered(COUNT))
    body = '{"question": "Kaç sipariş var?"}'
    assert post(server, body, Content_Type="application/json; charset=utf-8").status == 200


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "127.0.0.1.evil.example", None])
def test_another_host_name_is_refused_on_every_route(start, host):
    """DNS rebinding: the attacking page's requests carry its own name in Host."""
    body = '{"question": "Kaç sipariş var?"}'
    for reply_to in (
        lambda server: send(server, "GET", "/", Host=host),
        lambda server: send(server, "GET", "/api/info", Host=host),
        lambda server: post(server, body, Host=host),
    ):
        reply = refused(start, reply_to)
        assert (reply.status, reply.data) == (403, {"error": messages.WEB_FORBIDDEN_HOST})


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_an_unknown_path_is_a_404(start, method):
    reply = refused(start, lambda server: post(server, "{}", path="/nope") if method == "POST"
                    else send(server, "GET", "/nope"))
    assert (reply.status, reply.data) == (404, {"error": messages.WEB_NOT_FOUND})


# --- the server's surface ---


@pytest.mark.parametrize(
    ("path", "file_name", "content_type"),
    [
        ("/", "index.html", "text/html; charset=utf-8"),
        ("/app.js", "app.js", "text/javascript; charset=utf-8"),
        ("/style.css", "style.css", "text/css; charset=utf-8"),
        ("/?soru=1", "index.html", "text/html; charset=utf-8"),
    ],
)
def test_the_three_static_files_are_served(start, path, file_name, content_type):
    server, _ = start()
    reply = send(server, "GET", path)
    assert reply.status == 200
    assert reply.text == (STATIC_DIR / file_name).read_text(encoding="utf-8")
    assert reply.headers["Content-Type"] == content_type
    assert int(reply.headers["Content-Length"]) == len(reply.text.encode("utf-8"))
    for name, value in SECURITY_HEADERS.items():
        assert reply.headers[name] == value


def test_an_answer_carries_the_security_headers_too(start):
    server, _ = start(answered(COUNT))
    reply = ask(server, "Kaç sipariş var?")
    for name, value in SECURITY_HEADERS.items():
        assert reply.headers[name] == value


@pytest.mark.parametrize(
    "path",
    ["/web.py", "/.env", "/../ask.py", "/%2e%2e/.env", "/web_static/index.html", "/index.html",
     "/app.js/", "/web_static/"],
)
def test_nothing_else_is_served(start, path):
    server, _ = start()
    assert send(server, "GET", path).status == 404


def test_no_response_allows_another_origin(start):
    server, _ = start(answered(COUNT))
    preflight = send(server, "OPTIONS", "/api/ask", Origin="http://evil.example",
                     Access_Control_Request_Method="POST")
    assert preflight.status != 200              # the browser's permission request is not granted
    replies = [
        preflight,
        send(server, "GET", "/", Origin="http://evil.example"),
        send(server, "GET", "/api/info"),
        send(server, "GET", "/nope"),
        ask(server, "Kaç sipariş var?"),
    ]
    for reply in replies:
        assert not [name for name in reply.headers if name.lower().startswith("access-control-")]


def test_the_server_listens_on_loopback_only(start):
    server, _ = start()
    assert server.server_address[0] == "127.0.0.1"


@pytest.mark.parametrize("name", ["localhost", "127.0.0.1"])
def test_both_local_names_work(start, name):
    server, _ = start()
    assert send(server, "GET", "/", Host=f"{name}:{server.server_port}").status == 200
    assert send(server, "GET", "/", Host=name).status == 200


def test_a_port_in_use_is_an_error(start, dev_db_path):
    """On Windows too, where the standard library's default would let both servers start."""
    server, _ = start()
    with pytest.raises(OSError):
        web.make_server(dev_db_path, FakeLLM([]), Settings(), server.server_port)


def test_info_names_the_database_file_and_the_model(start, dev_db_path):
    server, _ = start()
    reply = send(server, "GET", "/api/info")
    assert reply.status == 200
    assert reply.data == {"database": "ecommerce_dev.db", "model": Settings().model}
    assert str(Path(dev_db_path).parent) not in reply.text


def test_a_crash_in_a_handler_is_a_plain_500(start, monkeypatch):
    def broken(*args):
        raise RuntimeError("a bug")

    monkeypatch.setattr(web, "Assistant", broken)
    server, _ = start()
    reply = ask(server, "Kaç sipariş var?")
    assert (reply.status, reply.data) == (500, {"error": messages.FAILED})
    assert "Traceback" not in reply.text and "a bug" not in reply.text
    # The lock was released: the next question is not left waiting.
    assert ask(server, "Kaç sipariş var?").status == 500


# --- the page, checked as text ---
# Plain string searches. They cannot prove that the page is safe; they stop the one-line
# change that would make it unsafe.


def page(name: str) -> str:
    return (STATIC_DIR / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "forbidden",
    ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
     "localStorage", "sessionStorage", "document.cookie"],
)
def test_the_script_never_parses_text_as_markup_and_stores_nothing(forbidden):
    assert forbidden not in page("app.js")


def test_the_script_writes_values_as_text():
    assert "textContent" in page("app.js")
    assert page("app.js").startswith('"use strict";')


def test_the_page_has_no_inline_script_or_style_and_loads_nothing_from_elsewhere():
    """The content security policy blocks inline script and style. Without its style the page
    would lose its look with no error on screen, so the two style searches guard that."""
    html = page("index.html")
    scripts = re.findall(r"<script\b[^>]*>", html)
    assert scripts and all("src=" in tag for tag in scripts)
    assert not re.search(r"\son\w+\s*=", html)          # onclick=, onload=, ...
    for forbidden in ("http://", "https://", "<style", "style="):
        assert forbidden not in html
    assert 'lang="tr"' in html and 'charset="utf-8"' in html


def test_the_thread_starts_with_nothing_between_its_tags():
    """The first-run text is shown by `.thread:empty + .intro`; a line break would hide it."""
    assert re.search(r'<main class="thread" id="thread" aria-live="polite"></main>\s*'
                     r'(<!--.*?-->\s*)?<section class="intro">', page("index.html"), re.DOTALL)
    assert ".thread:empty + .intro" in page("style.css")


# --- main ---


def test_a_missing_database_is_named(tmp_path, capsys):
    path = str(tmp_path / "yok.db")
    assert web.main(["--db", path], llm=FakeLLM([])) == 2
    assert capsys.readouterr().err.strip() == messages.DB_NOT_FOUND.format(path=path)


def test_a_missing_key_is_named(dev_db_path, capsys):
    assert web.main(["--db", dev_db_path, "--port", "0"]) == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_a_file_that_is_not_a_database_stops_the_start(tmp_path, capsys):
    path = tmp_path / "notlar.db"
    path.write_text("bu bir veritabanı değil " * 50, encoding="utf-8")
    assert web.main(["--db", str(path), "--port", "0"], llm=FakeLLM([])) == 2
    assert "okunamadı" in capsys.readouterr().err


def test_a_port_in_use_is_explained(dev_db_path, capsys):
    with closing(socket.socket()) as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert web.main(["--db", dev_db_path, "--port", str(port)], llm=FakeLLM([])) == 2
    error = capsys.readouterr().err
    assert error.startswith(messages.WEB_PORT_IN_USE.format(port=port, error="")[:25])
    assert "--port" in error


def test_a_normal_start_prints_the_address_and_ctrl_c_ends_it(dev_db_path, capsys, monkeypatch):
    def interrupted(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(web.WebServer, "serve_forever", interrupted)
    assert web.main(["--db", dev_db_path, "--port", "0"], llm=FakeLLM([])) == 0
    output = capsys.readouterr()
    assert re.fullmatch(
        re.escape(messages.WEB_STARTED).replace(r"\{url\}", r"http://127\.0\.0\.1:\d+"),
        output.out.strip(),
    )
    assert output.err == ""


def test_redirected_errors_are_utf8(repo_root):
    """As a real process: a redirected Windows console cannot print ş and ı by default."""
    hidden = ("PYTHONIOENCODING", "PYTHONUTF8")     # either would hide the encoding problem
    environment = {name: value for name, value in os.environ.items() if name not in hidden}
    process = subprocess.run(
        [sys.executable, "web.py", "--db", "yok.db"],
        cwd=repo_root, env=environment, capture_output=True, timeout=60,
    )
    assert process.returncode == 2
    assert "Veritabanı dosyası bulunamadı" in process.stderr.decode("utf-8")
