from typing import Any

from pydantic import BaseModel

from transcript_macro_analysis.core.llm import BaseLLMClient


class _Out(BaseModel):
    n: int


class _Echo(BaseLLMClient):
    """Concrete client whose ``structured_call`` returns ``_Out(n=len(prompt))``."""

    def structured_call(self, prompt: str, schema: type) -> Any:
        return _Out(n=len(prompt))


def test_batch_structured_call_default_calls_in_order() -> None:
    """The default ``batch_structured_call`` must call ``structured_call``
    once per prompt and preserve order."""
    client = _Echo()
    out = client.batch_structured_call(["", "ab", "abcd"], _Out)

    assert [o.n for o in out] == [0, 2, 4]


def test_batch_structured_call_returns_empty_list_for_empty_input() -> None:
    client = _Echo()
    assert client.batch_structured_call([], _Out) == []
