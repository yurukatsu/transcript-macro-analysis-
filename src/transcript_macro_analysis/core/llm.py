from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class BaseLLMClient(ABC):
    """Provider-agnostic LLM client returning Pydantic-typed structured output."""

    @abstractmethod
    def structured_call(self, prompt: str, schema: type[T]) -> T:
        """Run a single structured-output call.

        Args:
            prompt: The full prompt text to send to the model.
            schema: Pydantic model class describing the expected output shape.

        Returns:
            An instance of ``schema`` populated by the model.
        """

    def batch_structured_call(self, prompts: list[str], schema: type[T]) -> list[T]:
        """Run :meth:`structured_call` for each prompt in order.

        Subclasses may override with a real batch API for efficiency.

        Args:
            prompts: Prompt strings to evaluate, one call per element.
            schema: Pydantic model class describing each element's output.

        Returns:
            List of ``schema`` instances aligned 1:1 with ``prompts``.
        """
        return [self.structured_call(p, schema) for p in prompts]
