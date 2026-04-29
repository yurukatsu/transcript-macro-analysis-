import pydantic

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.cost_hedging_margin import (
    CostHedgingMarginMention,
    CostHedgingMarginTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """Cost-hedging-margin must inherit the rubric machinery."""
    assert issubclass(CostHedgingMarginTopic, BaseSentimentTopic)
    assert issubclass(CostHedgingMarginMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = CostHedgingMarginTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = CostHedgingMarginMention.model_fields
    for f in ("cost_driver", "hedge_status", "margin_outlook", "is_quantitative"):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = CostHedgingMarginMention(
        speaker_id="spk_001",
        quote="our jet fuel hedges roll off in Q1, then full spot exposure",
        sentiment=Sentiment(
            score=2,
            reason="hedges rolling off into compression",
            citations=["jet fuel hedges roll off in Q1"],
            confidence=4,
        ),
        cost_driver="fuel",
        hedge_status="rolling_off",
        margin_outlook="compression",
        is_quantitative=False,
    )
    again = CostHedgingMarginMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.cost_driver == "fuel"
    assert again.hedge_status == "rolling_off"
    assert again.margin_outlook == "compression"


def test_cost_driver_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    try:
        CostHedgingMarginMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            cost_driver="commodities",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "CostHedgingMarginMention.cost_driver should reject 'commodities'"
    )


def test_hedge_status_is_constrained_literal() -> None:
    """hedge_status Literal must reject values outside the allowed set."""
    try:
        CostHedgingMarginMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            hedge_status="locked_in",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "CostHedgingMarginMention.hedge_status should reject 'locked_in'"
    )


def test_margin_outlook_is_constrained_literal() -> None:
    """margin_outlook Literal must reject values outside the allowed set."""
    try:
        CostHedgingMarginMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            margin_outlook="declining",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "CostHedgingMarginMention.margin_outlook should reject 'declining'"
    )
