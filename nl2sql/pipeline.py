"""The order of the steps from question to answer. No other module knows it.

Plan, guard, execute, repair if needed, scrub, word the result, add the assumptions.
`Assistant._run_steps` is that list in code; docs/architecture.md draws it.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from nl2sql import messages
from nl2sql.config import Settings, estimate_cost_usd
from nl2sql.errors import ConfigError, GuardError, LLMError, QueryError
from nl2sql.executor import Database
from nl2sql.fewshot import select_examples
from nl2sql.formatting import fallback_answer, format_table, number_appears_in
from nl2sql.guard import check_sql
from nl2sql.llm import GeminiClient
from nl2sql.pii import scrub_rows, scrub_text
from nl2sql.prompts import (
    PLAN_SCHEMA,
    answer_messages,
    plan_from_json,
    plan_messages,
    repair_messages,
)
from nl2sql.schema import describe_database
from nl2sql.types import (
    Answer,
    Attempt,
    LLMClient,
    LLMResponse,
    Plan,
    QueryResult,
    Role,
    Status,
    Trace,
)

log = logging.getLogger("nl2sql.pipeline")

# How the guard ("write") and the engine ("forbidden") report a statement that is not a read.
_WRITE_KINDS = {"write", "forbidden"}

# These two behaviours are graded, so their wording is fixed and never left to the model.
_FIXED_REFUSALS = {
    "write_request": messages.READ_ONLY,
    "personal_data": messages.PERSONAL_DATA,
}


class Assistant:
    """Answers Turkish questions about one database."""

    def __init__(self, db_path: str, llm: LLMClient, settings: Settings) -> None:
        """Open the database and read its schema once, for all questions.

        Raises ConfigError when the database is missing or unreadable, so that the caller can
        stop with a clear message before any question is asked.
        """
        self._llm = llm
        self._settings = settings
        self._database = Database(
            db_path, max_rows=settings.max_rows, timeout_s=settings.query_timeout_s
        )
        try:
            self._schema_text = describe_database(db_path)
        # SQLite opens any file and notices only on the first read that it is not a database,
        # or that a table is missing.
        except sqlite3.Error as error:
            self._database.close()
            raise ConfigError(
                messages.DB_UNREADABLE.format(path=db_path, error=error)
            ) from error

    def close(self) -> None:
        """Close the database."""
        self._database.close()

    def ask(self, question: str, qid: object = None, context: str | None = None) -> Answer:
        """Answer one question. Never raises: a failure is an Answer with status `failed`.

        `context` is earlier conversation from the chat mode, passed on to the model as it is.
        """
        started = time.perf_counter()
        answer = Answer(id=qid, question=question, sql=None, rows=None, answer="")
        try:
            self._run_steps(answer, context)
        except LLMError as error:
            log.warning(messages.LLM_ERROR_LOG, error.kind, error)
            # "Try again later" is only true when the model was not reached. A reply we could
            # not use is our failure, and the eval harness must not ask that question again.
            reached = error.kind == "bad_response"
            _failed(answer, messages.FAILED if reached else messages.LLM_UNAVAILABLE)
        # One bad question must not end a batch, whatever went wrong.
        except Exception:
            log.exception("unexpected error while answering a question")
            _failed(answer, messages.FAILED)
        answer.trace.total_seconds = time.perf_counter() - started
        return answer

    def _run_steps(self, answer: Answer, context: str | None) -> None:
        """Fill in `answer`, one step after another. An LLMError from planning goes to ask()."""
        question, trace = answer.question, answer.trace
        if not question or not question.strip():
            return _clarified(answer, messages.EMPTY_QUESTION)

        examples = select_examples(question, self._settings.fewshot_k)
        plan = self._plan(
            trace, plan_messages(question, self._schema_text, examples, context)
        )
        while plan.action == "answer":
            sql = plan.sql
            try:
                sql = check_sql(plan.sql)
                result = self._database.run(sql)
            except (GuardError, QueryError) as error:
                kind = error.reason if isinstance(error, GuardError) else error.kind
                trace.attempts.append(Attempt(sql, kind, str(error)))
                # Never repaired: asking the model to fix a DELETE is asking it to find a way
                # through.
                if kind in _WRITE_KINDS:
                    return _blocked(answer)
                # Not repaired either: the error tells the model nothing it could correct, and
                # every retry could cost another full timeout.
                if kind == "timeout":
                    limit = self._settings.query_timeout_s
                    return _failed(answer, messages.TIMEOUT.format(seconds=limit))
                # The first query plus max_repairs corrected ones have all failed.
                if len(trace.attempts) > self._settings.max_repairs:
                    # Usually SELECT * by mistake, which a repair fixes. A question that still
                    # needs the column after every repair is a request for personal data.
                    if kind == "pii":
                        return _refused(answer, "personal_data", None)
                    return _failed(answer, messages.FAILED)
                plan = self._plan(
                    trace,
                    repair_messages(
                        question, self._schema_text, examples, sql, kind, str(error), context
                    ),
                )
            else:
                trace.attempts.append(Attempt(sql))
                return self._answered(answer, plan, sql, result)

        # The model chose not to query, at once or after seeing an error.
        if plan.action == "clarify":
            return _clarified(answer, plan.message or messages.CLARIFY_FALLBACK)
        return _refused(answer, plan.refusal_reason, plan.message)

    def _plan(self, trace: Trace, prompt: tuple[str, str]) -> Plan:
        """Ask the model for a plan: the first one, or a corrected one."""
        return plan_from_json(self._complete(trace, prompt, "plan", PLAN_SCHEMA).data)

    def _answered(self, answer: Answer, plan: Plan, sql: str, result: QueryResult) -> None:
        """The query ran: scrub the rows, word them, and add what the user has to know."""
        trace = answer.trace
        trace.db_seconds += result.seconds
        trace.columns = result.columns
        trace.truncated = result.truncated
        trace.assumptions = list(plan.assumptions)

        rows = scrub_rows(result.rows)
        parts = [self._sentence(answer, sql, result, rows)]
        # Added here and not by the model, because stating the assumption is a requirement and
        # must not depend on the model remembering it.
        parts += [f"{messages.ASSUMPTION_PREFIX}{text.rstrip('.')}." for text in plan.assumptions]
        if result.truncated:
            parts.append(messages.TRUNCATED_NOTE.format(n=len(rows)))
        # Scrubbed as a whole: the assumptions are the model's words too.
        _finish(answer, "answered", scrub_text(" ".join(parts)), sql=sql, rows=rows)

    def _sentence(
        self, answer: Answer, sql: str, result: QueryResult, rows: list[list[Any]]
    ) -> str:
        """The model's sentence about the rows, or a plain one built from them.

        The rows are already there, and nothing that goes wrong here may lose them. So a
        failed call or a wrong number leads to the fallback, never to a failed question.
        """
        # With nothing to describe, a call would only spend quota.
        if rows not in ([], [[None]]):
            table = format_table(result.columns, rows, self._settings.answer_rows)
            prompt = answer_messages(answer.question, sql, table, len(rows), result.truncated)
            try:
                sentence = self._complete(answer.trace, prompt, "answer").text.strip()
                if sentence and _states_the_number(rows, sentence):
                    return sentence
            except LLMError as error:
                log.warning(messages.LLM_ERROR_LOG, error.kind, error)
        answer.trace.used_fallback_answer = True
        return fallback_answer(result.columns, rows)

    def _complete(
        self,
        trace: Trace,
        prompt: tuple[str, str],
        role: Role,
        schema: dict[str, Any] | None = None,
    ) -> LLMResponse:
        """Call the model and add what the call cost to the trace."""
        system, user = prompt
        response = self._llm.complete(system, user, schema=schema, role=role)
        trace.llm_calls += 1
        trace.input_tokens += response.input_tokens
        trace.output_tokens += response.output_tokens
        trace.llm_seconds += response.seconds
        trace.estimated_cost_usd += estimate_cost_usd(
            response.model, response.input_tokens, response.output_tokens
        )
        if response.model not in trace.models:
            trace.models.append(response.model)
        return response


def build_assistant(
    db_path: str,
    settings: Settings | None = None,
    llm: LLMClient | None = None,
) -> Assistant:
    """Create an Assistant, filling in the settings from the environment and the Gemini client."""
    # Database checks this too, but only after the client below has asked for its API key. A
    # mistyped path should be reported as that, on a machine without a key as well.
    if not Path(db_path).is_file():
        raise ConfigError(messages.DB_NOT_FOUND.format(path=db_path))
    if settings is None:
        settings = Settings.from_env()
    if llm is None:
        llm = GeminiClient(settings)
    return Assistant(db_path, llm, settings)


def _states_the_number(rows: list[list[Any]], sentence: str) -> bool:
    """Check the sentence against the result when that is one row with one number in it.

    Longer results are not checked: the model may rightly shorten or leave out part of them.
    """
    if len(rows) != 1:
        return True
    numbers = [cell for cell in rows[0] if isinstance(cell, (int, float))]
    return len(numbers) != 1 or number_appears_in(numbers[0], sentence)


# --- One function per outcome. The Outcomes table in docs/architecture.md is their contract. ---


def _clarified(answer: Answer, text: str) -> None:
    _finish(answer, "clarified", scrub_text(text))


def _refused(answer: Answer, reason: str | None, model_message: str | None) -> None:
    answer.trace.refusal_reason = reason
    default = messages.NOT_IN_DATA if reason == "not_in_data" else messages.OUT_OF_SCOPE
    text = _FIXED_REFUSALS.get(reason) or model_message or default
    _finish(answer, "refused", scrub_text(text))


def _blocked(answer: Answer) -> None:
    _finish(answer, "blocked", messages.READ_ONLY)


def _failed(answer: Answer, text: str) -> None:
    attempts = answer.trace.attempts
    _finish(answer, "failed", text, sql=attempts[-1].sql if attempts else None)


def _finish(
    answer: Answer,
    status: Status,
    text: str,
    *,
    sql: str | None = None,
    rows: list[list[Any]] | None = None,
) -> None:
    """Every outcome sets all four fields here, so none can keep a leftover of another."""
    answer.trace.status = status
    answer.answer = text
    answer.sql = sql
    answer.rows = rows
