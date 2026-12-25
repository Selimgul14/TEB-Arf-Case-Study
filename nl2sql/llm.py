"""Gemini API client: JSON output, throttle, retry, model fallback, token counts. (WP-03)"""

from __future__ import annotations

from nl2sql.config import Settings
from nl2sql.types import LLMResponse, Role


class GeminiClient:
    """The LLMClient that talks to the Gemini API."""

    def __init__(self, settings: Settings) -> None:
        """Prepare the client, or raise ConfigError when no API key is set."""
        raise NotImplementedError("WP-03")

    def complete(
        self,
        system: str,
        user: str,
        *,
        schema: dict | None = None,
        role: Role = "plan",
    ) -> LLMResponse:
        """Send one prompt and return the reply, or raise LLMError."""
        raise NotImplementedError("WP-03")
