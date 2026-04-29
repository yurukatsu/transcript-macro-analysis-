import pydantic

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.oil_pricing_response import (
    OilPricingResponseMention,
    OilPricingResponseTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """Oil-pricing-response must inherit the rubric machinery."""
    assert issubclass(OilPricingResponseTopic, BaseSentimentTopic)
    assert issubclass(OilPricingResponseMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = OilPricingResponseTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = OilPricingResponseMention.model_fields
    for f in (
        "oil_cost_channel",
        "pass_through_mode",
        "lag_months",
        "elasticity_signal",
        "is_quantitative",
    ):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = OilPricingResponseMention(
        speaker_id="spk_001",
        quote="we adjust fuel surcharges weekly to keep up with diesel",
        sentiment=Sentiment(
            score=2,
            reason="dynamic fuel surcharge tied to diesel benchmark",
            citations=["adjust fuel surcharges weekly"],
            confidence=4,
        ),
        oil_cost_channel="fuel_surcharge",
        pass_through_mode="preemptive",
        lag_months=0.25,
        elasticity_signal="no_volume_impact",
        is_quantitative=False,
    )
    again = OilPricingResponseMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.oil_cost_channel == "fuel_surcharge"
    assert again.pass_through_mode == "preemptive"


def test_oil_cost_channel_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    try:
        OilPricingResponseMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            oil_cost_channel="diesel_levy",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "OilPricingResponseMention.oil_cost_channel should reject 'diesel_levy'"
    )


def test_pass_through_mode_is_constrained_literal() -> None:
    """pass_through_mode Literal must reject values outside the allowed set."""
    try:
        OilPricingResponseMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            pass_through_mode="passing_through",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "OilPricingResponseMention.pass_through_mode should reject 'passing_through'"
    )
