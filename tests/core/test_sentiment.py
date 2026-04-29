import pytest

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)


class _SubMention(SentimentMention):
    """Concrete sentiment-bearing mention."""


class _SubTopic(BaseSentimentTopic):
    name = "sub"
    description = "a topic for testing"
    mention_schema = _SubMention

    def score_rubric(self) -> dict[int, str]:
        return {
            -2: "anchor minus two",
            -1: "anchor minus one",
            0: "anchor zero",
            1: "anchor plus one",
            2: "anchor plus two",
        }


def test_sentiment_score_constraints() -> None:
    """Pydantic must reject scores outside [-2, +2] and confidence outside [1, 4]."""
    Sentiment(score=2, reason="r", confidence=4)
    Sentiment(score=-2, reason="r", confidence=1)

    with pytest.raises(ValueError):
        Sentiment(score=3, reason="r", confidence=2)
    with pytest.raises(ValueError):
        Sentiment(score=0, reason="r", confidence=5)
    with pytest.raises(ValueError):
        Sentiment(score=0, reason="r", confidence=0)


def test_prompt_embeds_score_rubric_verbatim() -> None:
    topic = _SubTopic()
    prompt = topic.build_extraction_prompt(
        section_text="[spk_001] hi", context={"company_name": "Test Co"}
    )

    for anchor in topic.score_rubric().values():
        assert anchor in prompt
    assert "Score rubric" in prompt


def test_prompt_embeds_default_confidence_rubric() -> None:
    topic = _SubTopic()
    prompt = topic.build_extraction_prompt("[spk_001] hi", {})
    for anchor in topic.confidence_rubric().values():
        assert anchor in prompt


def test_prompt_includes_topic_metadata_and_section_text() -> None:
    topic = _SubTopic()
    prompt = topic.build_extraction_prompt(
        "[spk_001] body line",
        {
            "company_name": "Acme",
            "start_datetime": "2026-01-01T13:00:00",
            "section_type": "report",
            "section_name": "q-and-a",
            "speakers_roster": "  - spk_001: A. Anderson",
        },
    )

    assert topic.name in prompt
    assert topic.description in prompt
    assert "Acme" in prompt
    assert "2026-01-01T13:00:00" in prompt
    assert "report / q-and-a" in prompt
    assert "spk_001: A. Anderson" in prompt
    assert "[spk_001] body line" in prompt


def test_prompt_handles_missing_context_keys() -> None:
    """Missing optional context keys must produce a usable prompt without KeyError."""
    topic = _SubTopic()
    prompt = topic.build_extraction_prompt("[spk_001] hi", {})

    assert "(unknown)" in prompt
    assert "(unspecified)" in prompt


def test_score_rubric_must_be_implemented_by_subclass() -> None:
    """A direct ``BaseSentimentTopic()`` cannot be instantiated."""
    with pytest.raises(TypeError):
        BaseSentimentTopic()  # type: ignore[abstract]
