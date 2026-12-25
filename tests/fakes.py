"""Test doubles: a scripted LLM, so that every test runs offline and spends no quota."""

from __future__ import annotations

import json
from typing import Any

from nl2sql.types import LLMResponse, Role


class FakeLLM:
    """Scripted stand-in for GeminiClient. Replies are consumed in order.

    A dict reply is structured output, a str reply is plain text, an Exception is raised.

    To prove how many calls were made, assert on `len(fake.calls)`. Running out of replies
    raises AssertionError, but code that catches every exception (Assistant.ask does, so
    that one bad question cannot end a batch) would swallow it. The call is recorded
    before anything is raised, so the count is right even then.
    """

    def __init__(self, replies: list[dict | str | Exception]) -> None:
        self._replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def complete(
        self,
        system: str,
        user: str,
        *,
        schema: dict[str, Any] | None = None,
        role: Role = "plan",
    ) -> LLMResponse:
        self.calls.append({"system": system, "user": user, "schema": schema, "role": role})
        if not self._replies:
            raise AssertionError("FakeLLM ran out of replies")
        reply = self._replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        is_json = isinstance(reply, dict)
        return LLMResponse(
            text=json.dumps(reply, ensure_ascii=False) if is_json else reply,
            data=reply if is_json else None,
            model="fake",
            input_tokens=100,
            output_tokens=20,
        )


def plan_reply(
    action: str = "answer",
    sql: str | None = None,
    assumptions: tuple[str, ...] | list[str] = (),
    message: str | None = None,
    refusal_reason: str | None = None,
    reasoning: str = "",
) -> dict[str, Any]:
    """The JSON a planning call returns, with the keys of PLAN_SCHEMA in its order."""
    return {
        "reasoning": reasoning,
        "action": action,
        "refusal_reason": refusal_reason,
        "sql": sql,
        "assumptions": list(assumptions),
        "message": message,
    }
