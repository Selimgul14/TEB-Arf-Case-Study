"""The plan, repair and answer prompts, and the JSON shape of a plan. (WP-04)"""

from __future__ import annotations

from nl2sql.types import Example, Plan

PLAN_SCHEMA: dict = {}


def plan_messages(
    question: str,
    schema_text: str,
    examples: list[Example],
    context: str | None = None,
) -> tuple[str, str]:
    """Return (system, user) for the call that turns a question into a plan."""
    raise NotImplementedError("WP-04")


def repair_messages(
    question: str,
    schema_text: str,
    examples: list[Example],
    failed_sql: str | None,
    error_kind: str,
    error: str,
    context: str | None = None,
) -> tuple[str, str]:
    """Return (system, user) for the call that corrects a query that failed."""
    raise NotImplementedError("WP-04")


def answer_messages(
    question: str,
    sql: str,
    table_text: str,
    row_count: int,
    truncated: bool,
) -> tuple[str, str]:
    """Return (system, user) for the call that words the result in Turkish."""
    raise NotImplementedError("WP-04")


def plan_from_json(data: dict) -> Plan:
    """Convert the model's JSON into a Plan, or raise LLMError when it is unusable."""
    raise NotImplementedError("WP-04")
