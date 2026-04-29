import pydantic

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.private_credit_deterioration import (
    PrivateCreditDeteriorationMention,
    PrivateCreditDeteriorationTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """Private credit deterioration must inherit the rubric machinery."""
    assert issubclass(PrivateCreditDeteriorationTopic, BaseSentimentTopic)
    assert issubclass(PrivateCreditDeteriorationMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = PrivateCreditDeteriorationTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = PrivateCreditDeteriorationMention.model_fields
    for f in ("signal_type", "direction", "borrower_segment", "is_quantitative"):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = PrivateCreditDeteriorationMention(
        speaker_id="spk_001",
        quote="non-accruals rose to 2.4% from 1.1% last quarter",
        sentiment=Sentiment(
            score=2,
            reason="material rise in non-accruals quantified vs prior period",
            citations=["non-accruals rose to 2.4% from 1.1% last quarter"],
            confidence=4,
        ),
        signal_type="non_accruals",
        direction="deteriorating",
        borrower_segment="middle market",
        is_quantitative=True,
    )
    again = PrivateCreditDeteriorationMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.signal_type == "non_accruals"
    assert again.direction == "deteriorating"
    assert again.borrower_segment == "middle market"


def test_signal_type_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    try:
        PrivateCreditDeteriorationMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            signal_type="bad_loans",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "PrivateCreditDeteriorationMention.signal_type should reject 'bad_loans'"
    )


def test_direction_is_constrained_literal() -> None:
    """direction Literal must reject values outside the allowed set."""
    try:
        PrivateCreditDeteriorationMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            direction="worsening",  # type: ignore[arg-type]  not a valid literal value
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "PrivateCreditDeteriorationMention.direction should reject 'worsening'"
    )
