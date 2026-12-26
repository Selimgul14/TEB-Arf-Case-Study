"""A local web page for the Kuzey Market assistant: the same Assistant as ask.py, in a browser.

python web.py --db PATH [--port 8000] [--verbose]

The page sends a question and shows the reply. It has no ability the command line lacks: the
API takes a question, never SQL. The server listens on this machine only, because the page
has no login.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
from collections.abc import Callable
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from dotenv import load_dotenv

from nl2sql import messages
from nl2sql.config import Settings
from nl2sql.errors import ConfigError
from nl2sql.llm import GeminiClient
from nl2sql.pipeline import Assistant
from nl2sql.types import LLMClient

log = logging.getLogger("nl2sql.web")

EXIT_OK = 0
EXIT_USAGE = 2              # the code argparse uses for bad arguments

MAX_BODY_BYTES = 16_384     # a question is a sentence
MAX_QUESTION_CHARS = 1_000  # the whole text goes into a prompt
MAX_CLARIFY_CHARS = 2_000   # each of the two texts of a clarification round
# A body over the limit is refused, but it is read first, up to this size, so that the
# refusal can arrive. Handler._read_body explains why.
MAX_READ_BYTES = 1_000_000

STATIC_DIR = Path(__file__).resolve().parent / "web_static"
# URL path -> (file name, content type). A path is looked up here and never joined to a
# directory, so there is nothing to traverse.
STATIC_FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


class Refusal(Exception):
    """A request the server will not run: an HTTP status and a Turkish text for the page."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status = status
        self.text = text


class Handler(BaseHTTPRequestHandler):
    """Answers one request. protocol_version stays HTTP/1.0: every response closes its
    connection, so there is no keep-alive state to reason about."""

    server: WebServer
    body: bytes | None          # set by _handle before the request is judged

    def do_GET(self) -> None:
        self._handle(self._get)

    def do_POST(self) -> None:
        self._handle(self._post)

    def _handle(self, route: Callable[[str], None]) -> None:
        """Run one route. A refusal becomes its status, and a bug becomes a plain 500."""
        try:
            self.body = self._read_body()       # before anything can refuse the request
            self._check_host()
            # The path without its query string, so that "/?x=1" is still the page.
            route(urlsplit(self.path).path)
        except Refusal as refusal:
            self._send_json(refusal.status, {"error": refusal.text})
        except ConnectionError:
            # The browser went away, for example a reload while a question was running.
            # There is nobody left to answer.
            log.info("the browser closed the connection before the reply")
        except Exception:
            # Logged here, so that a traceback never reaches the browser.
            log.exception("unexpected error while handling %s %s", self.command, self.path)
            self._send_json(500, {"error": messages.FAILED})

    def _read_body(self) -> bytes | None:
        """The request body, or None when the request does not say how long it is.

        Read before the request is judged, and also when it is about to be refused: closing
        a connection that still holds unread data resets it on Windows, and the client then
        gets a network error in place of the refusal.
        """
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal():      # missing (every GET), not a number, or negative
            return None
        return self.rfile.read(min(int(length), MAX_READ_BYTES))

    def _check_host(self) -> None:
        """Refuse a request that was addressed to any name but this machine's own.

        DNS rebinding: a site whose name is re-pointed at 127.0.0.1 would be the same origin
        as this page and could read answers. Its requests carry its own name in Host.
        """
        host = self.headers.get("Host", "").partition(":")[0]      # without the port
        if host not in ("127.0.0.1", "localhost"):
            raise Refusal(403, messages.WEB_FORBIDDEN_HOST)

    def _get(self, path: str) -> None:
        if path == "/api/info":
            info = {"database": Path(self.server.db_path).name, "model": self.server.settings.model}
            return self._send_json(200, info)
        if path not in STATIC_FILES:
            raise Refusal(404, messages.WEB_NOT_FOUND)
        name, content_type = STATIC_FILES[path]
        # Read on each request: the files are a few kilobytes, and an edit shows on reload.
        self._send(200, content_type, (STATIC_DIR / name).read_bytes())

    def _post(self, path: str) -> None:
        if path != "/api/ask":
            raise Refusal(404, messages.WEB_NOT_FOUND)
        question, context = self._read_question()
        # One question at a time: the free tier allows no parallel calls. The Assistant is
        # built inside this request's thread, because a SQLite connection cannot be used from
        # any thread but the one that opened it.
        with self.server.lock:
            assistant = Assistant(self.server.db_path, self.server.llm, self.server.settings)
            try:
                answer = assistant.ask(question, context=context)
            finally:
                assistant.close()
        # The two shapes the batch file and --trace already write; the page gets no third.
        self._send_json(200, {"result": answer.to_result(), "trace": asdict(answer.trace)})

    def _read_question(self) -> tuple[str, str | None]:
        """Check the request body and return the question to ask and its context.

        Every check raises Refusal, and all of them come before the model is called.
        """
        # A page on any site can post text/plain here without the browser asking first, and
        # every such request would spend quota. JSON makes the browser ask permission (a
        # CORS preflight), and this server never grants it.
        if self.headers.get_content_type() != "application/json":
            raise Refusal(415, messages.WEB_BAD_REQUEST)
        if self.body is None:
            raise Refusal(400, messages.WEB_BAD_REQUEST)
        if len(self.body) > MAX_BODY_BYTES:
            raise Refusal(413, messages.WEB_QUESTION_TOO_LONG.format(limit=MAX_QUESTION_CHARS))
        try:
            body = json.loads(self.body.decode("utf-8"))
        # ValueError covers broken JSON and bytes that are not UTF-8. RecursionError is a
        # body of thousands of opening brackets.
        except (ValueError, RecursionError):
            raise Refusal(400, messages.WEB_BAD_REQUEST) from None

        # Only these two fields are read. Anything else in the body is ignored, so there is
        # no way to hand this server SQL.
        question = body.get("question") if isinstance(body, dict) else None
        if not isinstance(question, str):
            raise Refusal(400, messages.WEB_BAD_REQUEST)
        if not question.strip():
            raise Refusal(400, messages.EMPTY_QUESTION)
        if len(question) > MAX_QUESTION_CHARS:
            raise Refusal(400, messages.WEB_QUESTION_TOO_LONG.format(limit=MAX_QUESTION_CHARS))
        clarify = body.get("clarify")
        if clarify is None:
            return question, None
        if not isinstance(clarify, dict) or not all(
            isinstance(clarify.get(key), str) and len(clarify[key]) <= MAX_CLARIFY_CHARS
            for key in ("question", "clarification")
        ):
            raise Refusal(400, messages.WEB_BAD_REQUEST)
        # The same exchange ask.py's chat mode builds: the reply answers the original question.
        context = messages.CHAT_CONTEXT.format(
            question=clarify["question"], clarification=clarify["clarification"], reply=question
        )
        return clarify["question"], context

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        # "replace" for the reason ask.py gives: JSON can carry half of an emoji, which UTF-8
        # cannot encode, and one such character must not turn an answer into an error.
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8", errors="replace")
        self._send(status, "application/json", body)

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        """Send one response. Every response this module writes goes through here.

        No Access-Control header is sent anywhere: their absence keeps other sites out.
        """
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")      # Turkish letters
        # Lets the browser tell a complete reply from one that was cut off.
        self.send_header("Content-Length", str(len(body)))
        # The browser must not guess that JSON is HTML.
        self.send_header("X-Content-Type-Options", "nosniff")
        # Answers contain customer names; nothing stays in the browser's cache.
        self.send_header("Cache-Control", "no-store")
        # An inline script that a bug let into the page does not run, and the page can load
        # nothing from another host.
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Send the standard library's request log through logging: shown with --verbose."""
        log.info("%s %s", self.address_string(), format % args)


class WebServer(ThreadingHTTPServer):
    """Carries what every request needs. Threaded so that an idle browser socket cannot
    block the page; the lock below still lets only one question run at a time."""

    daemon_threads = True       # Ctrl+C must not wait for a request that is still running
    # Address reuse means two things. On Windows it lets a second copy of this server start
    # on the same port without an error, and the browser then reaches either one: off.
    # Elsewhere it lets the server start again right after it stopped, which Linux otherwise
    # refuses for about a minute, and a second copy is refused either way: on.
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, db_path: str, llm: LLMClient, settings: Settings, port: int) -> None:
        # 127.0.0.1 and nothing else: on any other address, everyone on the network could
        # spend the quota and read customer names.
        super().__init__(("127.0.0.1", port), Handler)
        self.db_path, self.llm, self.settings = db_path, llm, settings
        self.lock = threading.Lock()


def make_server(db_path: str, llm: LLMClient, settings: Settings, port: int = 0) -> WebServer:
    """Port 0 lets the operating system choose a free port, which is what the tests use."""
    return WebServer(db_path, llm, settings, port)


def main(argv: list[str] | None = None, *, llm: LLMClient | None = None) -> int:
    """Serve the page until Ctrl+C and return the exit code. Only the tests pass `llm`."""
    # The next lines are the twin of the first lines of ask.main, which explains them: a
    # redirected Windows console cannot print ş, ı and ğ, and a .env written by PowerShell
    # is UTF-16. A shared helper would be a new module for six lines.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        load_dotenv()
    except UnicodeDecodeError:
        print(messages.ENV_UNREADABLE, file=sys.stderr)
        return EXIT_USAGE
    args = _parse_arguments(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(message)s"
    )
    try:
        llm, settings = _check_setup(args.db, llm)
    except ConfigError as error:
        print(error, file=sys.stderr)
        return EXIT_USAGE
    try:
        server = make_server(args.db, llm, settings, args.port)
    # OverflowError is a port number outside 0-65535.
    except (OSError, OverflowError) as error:
        print(messages.WEB_PORT_IN_USE.format(port=args.port, error=error), file=sys.stderr)
        return EXIT_USAGE
    # Flushed, so that the line also shows at once when stdout is a pipe.
    print(messages.WEB_STARTED.format(url=f"http://127.0.0.1:{server.server_port}"), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass                    # Ctrl+C is the normal way to stop a server
    finally:
        server.server_close()
    return EXIT_OK


def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Kuzey Market veri asistanını bu bilgisayarda bir web sayfası olarak açar. "
                    "Veritabanında yalnızca okuma yapar."
    )
    parser.add_argument("--db", required=True, metavar="DOSYA", help="SQLite veritabanının yolu")
    parser.add_argument(
        "--port", type=int, default=8000, metavar="PORT", help="dinlenecek port (varsayılan: 8000)"
    )
    parser.add_argument("--verbose", action="store_true", help="ayrıntılı günlük gösterir")
    return parser.parse_args(argv)


def _check_setup(db_path: str, llm: LLMClient | None) -> tuple[LLMClient, Settings]:
    """Find every start-up problem before the server listens, or raise ConfigError.

    Returns the model client and the settings that all requests share.
    """
    if not Path(db_path).is_file():
        raise ConfigError(messages.DB_NOT_FOUND.format(path=db_path))
    settings = Settings.from_env()
    if llm is None:
        # One client for every request: it holds the pacing clock and the fallback state,
        # and both must outlive a single question. Raises ConfigError without an API key.
        llm = GeminiClient(settings)
    # Built once and closed: this proves that the schema can be read, so the first question
    # does not discover it.
    Assistant(db_path, llm, settings).close()
    return llm, settings


if __name__ == "__main__":
    sys.exit(main())
