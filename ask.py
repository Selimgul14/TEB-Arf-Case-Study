"""Command line for the Kuzey Market assistant: one question, a batch of questions, or a chat.

python ask.py --db PATH --question "TEXT" [--json] [--trace FILE]
python ask.py --db PATH --batch IN.json --out OUT.json [--trace FILE]
python ask.py --db PATH --chat

This is the only module that prints. Answers go to stdout; progress, warnings and errors go
to stderr, so that a script can read stdout as it is.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from contextlib import AbstractContextManager, closing, nullcontext
from dataclasses import asdict
from pathlib import Path
from typing import Any, TextIO

from dotenv import load_dotenv

from nl2sql import messages
from nl2sql.errors import ConfigError
from nl2sql.pipeline import Assistant, build_assistant
from nl2sql.turkish import fold_tr
from nl2sql.types import Answer, LLMClient

log = logging.getLogger("nl2sql.cli")

EXIT_OK = 0
EXIT_USAGE = 2              # the code argparse uses for bad arguments
EXIT_INTERRUPTED = 130      # what shells report for Ctrl+C

# "replace" because JSON can carry half of an emoji ("\ud83d"), which UTF-8 cannot encode. One
# such character, from the input or from the model, must not end a batch.
_TEXT_FILE: dict[str, Any] = {"encoding": "utf-8", "errors": "replace", "newline": "\n"}


def main(argv: list[str] | None = None, *, llm: LLMClient | None = None) -> int:
    """Run one command and return its exit code. Only the tests pass `llm`."""
    # Before anything is printed: on Windows a redirected stream defaults to a code page that
    # lacks ş, ı and ğ, and printing them raises UnicodeEncodeError. stdin matters for the chat
    # in a terminal that pipes its input, such as Git Bash.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    # Variables that are already set win over the file, so a grader's own key is used even if a
    # .env is lying around.
    try:
        load_dotenv()
    except UnicodeDecodeError:
        # `echo GEMINI_API_KEY=... > .env` in Windows PowerShell writes UTF-16.
        print(messages.ENV_UNREADABLE, file=sys.stderr)
        return EXIT_USAGE
    args = _parse_arguments(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(message)s"
    )
    try:
        # Read before the assistant is built, so a bad file is reported at once.
        items = _read_batch(args.batch) if args.batch is not None else []
        with (
            closing(build_assistant(args.db, llm=llm)) as assistant,
            _open_trace(args.trace) as trace_file,
        ):
            if args.batch is not None:
                _run_batch(assistant, items, Path(args.out), trace_file)
            elif args.chat:
                _run_chat(assistant, trace_file)
            else:
                _run_question(assistant, args.question, args.json, trace_file)
    except ConfigError as error:
        print(error, file=sys.stderr)
        return EXIT_USAGE
    except OSError as error:
        print(messages.FILE_ERROR.format(error=error), file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:
        print(messages.INTERRUPTED, file=sys.stderr)
        return EXIT_INTERRUPTED
    return EXIT_OK


def _parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Kuzey Market verileriyle ilgili Türkçe soruları yanıtlar. "
                    "Veritabanında yalnızca okuma yapar."
    )
    parser.add_argument("--db", required=True, metavar="DOSYA", help="SQLite veritabanının yolu")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--question", metavar="METİN", help="tek bir soruyu yanıtlar")
    mode.add_argument(
        "--batch", metavar="DOSYA", help="JSON dosyasındaki soruları yanıtlar; --out gerekir"
    )
    mode.add_argument("--chat", action="store_true", help="soru-cevap oturumu açar")
    parser.add_argument("--out", metavar="DOSYA", help="--batch sonuçlarının yazılacağı dosya")
    parser.add_argument(
        "--json", action="store_true", help="--question sonucunu JSON olarak yazdırır"
    )
    parser.add_argument(
        "--trace", metavar="DOSYA", help="süre, token ve deneme bilgilerini bu dosyaya yazar"
    )
    parser.add_argument("--verbose", action="store_true", help="ayrıntılı günlük gösterir")
    args = parser.parse_args(argv)
    # argparse cannot express these two, and ignoring the option silently would hide a mistake.
    if (args.batch is None) != (args.out is None):
        parser.error("--batch ve --out birlikte kullanılmalı")
    if args.json and args.question is None:
        parser.error("--json yalnızca --question ile kullanılabilir")
    return args


# --- one question ---


def _run_question(
    assistant: Assistant, question: str, as_json: bool, trace_file: TextIO | None
) -> None:
    answer = assistant.ask(question)
    _write_trace(trace_file, answer)
    if as_json:
        print(json.dumps(answer.to_result(), ensure_ascii=False, indent=2))
    else:
        _print_answer(answer)


def _print_answer(answer: Answer) -> None:
    print(answer.answer)
    if answer.sql is not None:
        print(f"\nSQL:\n{answer.sql}")


# --- batch ---


def _read_batch(path: str) -> list[dict[str, Any]]:
    """Read the question file, or raise ConfigError with a message for the user."""
    try:
        # utf-8-sig also accepts a file saved with a byte-order mark by a Windows editor.
        items = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    # ValueError covers both broken JSON and a file that is not UTF-8.
    except (OSError, ValueError) as error:
        raise ConfigError(messages.BATCH_UNREADABLE.format(path=path, error=error)) from error
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and "question" in item for item in items
    ):
        raise ConfigError(messages.BATCH_MALFORMED.format(path=path))
    return items


def _run_batch(
    assistant: Assistant, items: list[dict[str, Any]], out: Path, trace_file: TextIO | None
) -> None:
    """Answer the questions one after another; the free tier's limits rule out parallel calls."""
    results: list[dict[str, Any]] = []
    # Written once before the first question, so that a path that cannot be written is
    # reported before any quota is spent.
    _write_results(out, results)
    for number, item in enumerate(items, 1):
        answer = _ask_safely(assistant, item["question"], item.get("id"))
        results.append(answer.to_result())
        # After every question: a run that is stopped at question 18 leaves 17 answers behind.
        try:
            _write_results(out, results)
        except OSError as error:
            # On Windows this fails while another program has the file open. The next write
            # contains everything again, so it is no reason to stop the batch.
            log.warning(messages.WRITE_RETRY_LOG, error)
        _write_trace(trace_file, answer)
        progress = messages.PROGRESS.format(
            number=number,
            total=len(items),
            id=answer.id,
            status=answer.trace.status,
            seconds=answer.trace.total_seconds,
        )
        print(progress, file=sys.stderr)
    # Not caught this time: if the file still cannot be written, the user has to know.
    _write_results(out, results)


def _ask_safely(assistant: Assistant, question: Any, qid: Any) -> Answer:
    """Assistant.ask does not raise. If a bug ever makes it, the batch still goes on."""
    try:
        return assistant.ask(question, qid=qid)
    except Exception:
        log.exception("unexpected error in Assistant.ask")
        return Answer(id=qid, question=question, sql=None, rows=None, answer=messages.FAILED)


def _write_results(path: Path, results: list[dict[str, Any]]) -> None:
    """Replace the file in one step, so that a reader never sees half of it."""
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", **_TEXT_FILE) as file:
        json.dump(results, file, ensure_ascii=False, indent=2)
    os.replace(temporary, path)


# --- chat ---


def _run_chat(assistant: Assistant, trace_file: TextIO | None) -> None:
    """Ask and answer until an empty line, 'çıkış' or the end of the input.

    The only memory is one round of clarification: the reply to a clarifying question is
    answered as the original question, with the exchange as context.
    """
    print(messages.CHAT_WELCOME)
    unclear: Answer | None = None
    while True:
        try:
            text = input(messages.CHAT_PROMPT).strip()
        except EOFError:
            return
        # Folded, so that ÇIKIŞ and cikis work as well.
        if fold_tr(text) in ("", "cikis", "exit"):
            return
        if unclear is None:
            answer = assistant.ask(text)
            unclear = answer if answer.trace.status == "clarified" else None
        else:
            context = messages.CHAT_CONTEXT.format(
                question=unclear.question, clarification=unclear.answer, reply=text
            )
            answer = assistant.ask(unclear.question, context=context)
            unclear = None
        _write_trace(trace_file, answer)
        _print_answer(answer)
        print()


# --- diagnostics: never part of results.json, which holds the brief's five keys only ---


def _open_trace(path: str | None) -> AbstractContextManager[TextIO | None]:
    return open(path, "w", **_TEXT_FILE) if path is not None else nullcontext()


def _write_trace(file: TextIO | None, answer: Answer) -> None:
    """Add one line of JSON for this question."""
    if file is not None:
        file.write(json.dumps({"id": answer.id, **asdict(answer.trace)}, ensure_ascii=False) + "\n")
        file.flush()        # readable while a long batch is still running


if __name__ == "__main__":
    sys.exit(main())
