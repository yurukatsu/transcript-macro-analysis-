import pydantic

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.oil_margin_squeeze import (
    OilMarginSqueezeMention,
    OilMarginSqueezeTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """Oil-margin-squeeze must inherit the rubric machinery."""
    assert issubclass(OilMarginSqueezeTopic, BaseSentimentTopic)
    assert issubclass(OilMarginSqueezeMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = OilMarginSqueezeTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = OilMarginSqueezeMention.model_fields
    for f in ("oil_cost_type", "hedge_status", "margin_outlook", "is_quantitative"):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = OilMarginSqueezeMention(
        speaker_id="spk_001",
        quote="our jet fuel hedges roll off in Q1, taking us to spot",
        sentiment=Sentiment(
            score=2,
            reason="jet fuel hedge roll-off into spot exposure",
            citations=["jet fuel hedges roll off in Q1"],
            confidence=4,
        ),
        oil_cost_type="jet_fuel",
        hedge_status="rolling_off",
        margin_outlook="compression",
        is_quantitative=False,
    )
    again = OilMarginSqueezeMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.oil_cost_type == "jet_fuel"
    assert again.hedge_status == "rolling_off"
    assert again.margin_outlook == "compression"


def test_oil_cost_type_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    try:
        OilMarginSqueezeMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            oil_cost_type="kerosene",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "OilMarginSqueezeMention.oil_cost_type should reject 'kerosene'"
    )


def test_hedge_status_is_constrained_literal() -> None:
    """hedge_status Literal must reject values outside the allowed set."""
    try:
        OilMarginSqueezeMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            hedge_status="locked_in",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "OilMarginSqueezeMention.hedge_status should reject 'locked_in'"
    )
