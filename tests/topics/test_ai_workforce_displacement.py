import pydantic

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.ai_workforce_displacement import (
    AIWorkforceDisplacementMention,
    AIWorkforceDisplacementTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """AI workforce displacement must inherit the rubric machinery."""
    assert issubclass(AIWorkforceDisplacementTopic, BaseSentimentTopic)
    assert issubclass(AIWorkforceDisplacementMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = AIWorkforceDisplacementTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = AIWorkforceDisplacementMention.model_fields
    for f in ("status", "affected_function", "is_quantitative"):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = AIWorkforceDisplacementMention(
        speaker_id="spk_001",
        quote="we plan to reduce headcount by 10% via AI by year-end",
        sentiment=Sentiment(
            score=2,
            reason="explicit quantified workforce reduction tied to AI",
            citations=["reduce headcount by 10% via AI by year-end"],
            confidence=4,
        ),
        status="planning",
        affected_function="back office",
        is_quantitative=True,
    )
    again = AIWorkforceDisplacementMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.status == "planning"
    assert again.affected_function == "back office"
    assert again.is_quantitative is True


def test_status_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    try:
        AIWorkforceDisplacementMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            status="laying_off",  # type: ignore[arg-type]  not a valid literal value
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "AIWorkforceDisplacementMention.status should reject 'laying_off'"
    )
