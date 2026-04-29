from typing import Any, TypeVar

from langchain_ollama import ChatOllama
from pydantic import BaseModel

from ..core.llm import BaseLLMClient

T = TypeVar("T", bound=BaseModel)


class OllamaClient(BaseLLMClient):
    """:class:`BaseLLMClient` backed by ``langchain_ollama.ChatOllama``."""

    def __init__(
        self,
        model: str = "llama3.1",
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> None:
        """Configure the underlying ChatOllama client.

        Args:
            model: Ollama model tag (e.g. ``"qwen3.5:9b"``,
                ``"qwen3.5:0.8b"``).
            temperature: Sampling temperature; ``0.0`` for deterministic
                structured extraction.
            **kwargs: Forwarded to :class:`ChatOllama`. Notably ``num_ctx``
                to enlarge the context window beyond Ollama's default 2048
                tokens for long sections.
        """
        self._chat = ChatOllama(model=model, temperature=temperature, **kwargs)

    def structured_call(self, prompt: str, schema: type[T]) -> T:
        """Run a single structured-output call against the local Ollama server.

        Args:
            prompt: The full prompt text to send.
            schema: Pydantic model class describing the expected output.

        Returns:
            An instance of ``schema`` returned by the model.
        """
        result = self._chat.with_structured_output(schema).invoke(prompt)
        return result  # type: ignore[return-value]
