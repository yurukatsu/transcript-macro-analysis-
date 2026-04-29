from typing import Any

from transcript_macro_analysis.core.schema import BaseMention
from transcript_macro_analysis.core.topic import BaseTopic


class _Mention(BaseMention):
    """Mention with one extra field, used to verify wrapper schema generation."""

    score: int


class _Topic(BaseTopic):
    """Minimal concrete topic for testing the base behaviour."""

    name = "test_topic"
    description = "a test topic"
    mention_schema = _Mention

    def build_extraction_prompt(
        self, section_text: str, context: dict[str, Any]
    ) -> str:
        return f"PROMPT::{section_text}"


def test_mention_list_schema_wraps_subclass_correctly() -> None:
    topic = _Topic()
    schema = topic.mention_list_schema

    assert schema.__name__ == "_MentionList"
    assert "mentions" in schema.model_fields

    instance = schema(
        mentions=[_Mention(speaker_id="s", quote="q", score=1)],
    )
    assert isinstance(instance.mentions[0], _Mention)
    assert instance.mentions[0].score == 1


def test_mention_list_schema_is_cached() -> None:
    topic = _Topic()
    assert topic.mention_list_schema is topic.mention_list_schema


def test_is_relevant_default_accepts_everything() -> None:
    topic = _Topic()
    assert topic.is_relevant("anything") is True
    assert topic.is_relevant("") is True
