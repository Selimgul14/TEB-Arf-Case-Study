"""Example question-SQL pairs for the plan prompt, and their selection. (WP-04)"""

from __future__ import annotations

from nl2sql.types import Example

EXAMPLES: list[Example] = []


def select_examples(question: str, k: int) -> list[Example]:
    """Return the k examples closest to the question; 0 means all, negative means none."""
    raise NotImplementedError("WP-04")
