"""Data contracts shared by every module. Frozen after WP-01."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Action = Literal["answer", "clarify", "refuse"]
RefusalReason = Literal["write_request", "personal_data", "not_in_data", "out_of_scope"]
Status = Literal["answered", "clarified", "refused", "blocked", "failed"]
Role = Literal["plan", "answer"]


@dataclass(frozen=True)
class Plan:
    """What the planning call decided to do with one question."""

    action: Action
    sql: str | None = None                      # set only when action == "answer"
    assumptions: tuple[str, ...] = ()           # Turkish sentences, shown to the user
    message: str | None = None                  # Turkish clarifying question or refusal text
    refusal_reason: RefusalReason | None = None
    reasoning: str = ""                         # the model's short working; kept for the trace only


@dataclass(frozen=True)
class Example:
    """One few-shot example: a question and the plan we want for it."""

    question: str
    sql: str
    assumptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class QueryResult:
    """Rows returned by one executed query."""

    columns: list[str]
    rows: list[list[Any]]                       # cells are int, float, str or None
    truncated: bool                             # True when more than max_rows were available
    seconds: float


@dataclass(frozen=True)
class LLMResponse:
    """One reply from the model, with what it cost."""

    text: str
    data: dict[str, Any] | None = None          # parsed JSON when a schema was requested
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0                      # includes thinking tokens: they are billed as output
    seconds: float = 0.0
    cached: bool = False


class LLMClient(Protocol):
    """Anything that can answer a prompt. GeminiClient and the test fake both satisfy it."""

    def complete(
        self,
        system: str,
        user: str,
        *,
        schema: dict[str, Any] | None = None,
        role: Role = "plan",
    ) -> LLMResponse: ...


@dataclass
class Attempt:
    """One SQL statement the pipeline tried, and how it ended."""

    sql: str | None
    error_kind: str | None = None               # None when the attempt succeeded
    error: str | None = None


@dataclass
class Trace:
    """Diagnostics for one question. Never part of results.json."""

    status: Status = "failed"
    refusal_reason: str | None = None
    assumptions: list[str] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    truncated: bool = False
    used_fallback_answer: bool = False
    models: list[str] = field(default_factory=list)
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    llm_seconds: float = 0.0
    db_seconds: float = 0.0
    total_seconds: float = 0.0
    estimated_cost_usd: float = 0.0


@dataclass
class Answer:
    """The assistant's reply to one question."""

    id: Any
    question: str
    sql: str | None
    rows: list[list[Any]] | None
    answer: str
    trace: Trace = field(default_factory=Trace)

    def to_result(self) -> dict[str, Any]:
        """The five keys the brief requires in results.json, and nothing else."""
        return {
            "id": self.id,
            "question": self.question,
            "sql": self.sql,
            "rows": self.rows,
            "answer": self.answer,
        }
