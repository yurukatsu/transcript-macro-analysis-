from typing import Any, TypeVar

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from ..core.llm import BaseLLMClient

T = TypeVar("T", bound=BaseModel)


class OpenAIClient(BaseLLMClient):
    """:class:`BaseLLMClient` backed by ``langchain_openai.ChatOpenAI``."""

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> None:
        """Configure the underlying ChatOpenAI client.

        Args:
            model: OpenAI model id (e.g. ``"gpt-4o-mini"``).
            temperature: Sampling temperature; ``0.0`` for deterministic
                structured extraction.
            **kwargs: Forwarded to :class:`ChatOpenAI` (api_key, base_url,
                timeout, max_retries, etc.).
        """
        self._chat = ChatOpenAI(model=model, temperature=temperature, **kwargs)

    def structured_call(self, prompt: str, schema: type[T]) -> T:
        """Run a single structured-output call against OpenAI.

        Args:
            prompt: The full prompt text to send.
            schema: Pydantic model class describing the expected output.

        Returns:
            An instance of ``schema`` returned by the model.
        """
        result = self._chat.with_structured_output(schema).invoke(prompt)
        return result  # type: ignore[return-value]
