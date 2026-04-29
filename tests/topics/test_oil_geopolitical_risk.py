import pydantic

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.oil_geopolitical_risk import (
    OilGeopoliticalRiskMention,
    OilGeopoliticalRiskTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """Oil-geopolitical-risk must inherit the rubric machinery."""
    assert issubclass(OilGeopoliticalRiskTopic, BaseSentimentTopic)
    assert issubclass(OilGeopoliticalRiskMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = OilGeopoliticalRiskTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = OilGeopoliticalRiskMention.model_fields
    for f in ("risk_theme", "uncertainty_language", "is_quantitative"):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = OilGeopoliticalRiskMention(
        speaker_id="spk_001",
        quote="we are re-routing tankers around Hormuz given the situation",
        sentiment=Sentiment(
            score=2,
            reason="concrete operating change attributed to Hormuz risk",
            citations=["re-routing tankers around Hormuz"],
            confidence=4,
        ),
        risk_theme="hormuz",
        uncertainty_language="high",
        is_quantitative=False,
    )
    again = OilGeopoliticalRiskMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.risk_theme == "hormuz"
    assert again.uncertainty_language == "high"


def test_risk_theme_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    try:
        OilGeopoliticalRiskMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            risk_theme="taiwan",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError("OilGeopoliticalRiskMention.risk_theme should reject 'taiwan'")


def test_uncertainty_language_is_constrained_literal() -> None:
    """uncertainty_language Literal must reject values outside the allowed set."""
    try:
        OilGeopoliticalRiskMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            uncertainty_language="extreme",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "OilGeopoliticalRiskMention.uncertainty_language should reject 'extreme'"
    )
