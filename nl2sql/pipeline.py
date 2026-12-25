"""The order of the steps from question to answer: plan, guard, execute, repair, word it. (WP-05)"""

from __future__ import annotations

from nl2sql.config import Settings
from nl2sql.types import Answer, LLMClient


class Assistant:
    """Answers Turkish questions about one database."""

    def __init__(self, db_path: str, llm: LLMClient, settings: Settings) -> None:
        """Open the database and read its schema once, for all questions."""
        raise NotImplementedError("WP-05")

    def ask(self, question: str, qid: object = None, context: str | None = None) -> Answer:
        """Answer one question. Never raises: a failure is an Answer with status `failed`."""
        raise NotImplementedError("WP-05")

    def close(self) -> None:
        """Close the database."""
        raise NotImplementedError("WP-05")


def build_assistant(
    db_path: str,
    settings: Settings | None = None,
    llm: LLMClient | None = None,
) -> Assistant:
    """Create an Assistant, filling in the settings from the environment and the Gemini client."""
    raise NotImplementedError("WP-05")
