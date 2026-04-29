from typing import Any, TypeVar

from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel

from ..core.llm import BaseLLMClient

T = TypeVar("T", bound=BaseModel)


class AnthropicClient(BaseLLMClient):
    """:class:`BaseLLMClient` backed by ``langchain_anthropic.ChatAnthropic``."""

    def __init__(
        self,
        model: str = "claude-sonnet-4-6",
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> None:
        """Configure the underlying ChatAnthropic client.

        Args:
            model: Anthropic model id. Defaults to ``"claude-sonnet-4-6"``;
                use ``"claude-opus-4-7"`` for the most capable model or
                ``"claude-haiku-4-5"`` for the fastest.
            temperature: Sampling temperature; ``0.0`` for deterministic
                structured extraction.
            **kwargs: Forwarded to :class:`ChatAnthropic` (api_key,
                max_tokens, timeout, max_retries, etc.). The
                ``ANTHROPIC_API_KEY`` environment variable is read by
                default if no ``api_key`` is supplied.
        """
        self._chat = ChatAnthropic(model=model, temperature=temperature, **kwargs)

    def structured_call(self, prompt: str, schema: type[T]) -> T:
        """Run a single structured-output call against the Anthropic API.

        Args:
            prompt: The full prompt text to send.
            schema: Pydantic model class describing the expected output.

        Returns:
            An instance of ``schema`` returned by the model.
        """
        result = self._chat.with_structured_output(schema).invoke(prompt)
        return result  # type: ignore[return-value]
