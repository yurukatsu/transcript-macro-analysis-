from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    Sentiment,
    SentimentMention,
)
from transcript_macro_analysis.topics.datacenter_capex import (
    DatacenterCapexMention,
    DatacenterCapexTopic,
)


def test_topic_is_a_sentiment_topic() -> None:
    """Datacenter capex must inherit the rubric machinery."""
    assert issubclass(DatacenterCapexTopic, BaseSentimentTopic)
    assert issubclass(DatacenterCapexMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    """Every score in [-2, +2] must have a non-empty anchor."""
    rubric = DatacenterCapexTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()


def test_mention_schema_carries_topic_specific_fields() -> None:
    fields = DatacenterCapexMention.model_fields
    for f in ("direction", "bottleneck", "region", "is_quantitative"):
        assert f in fields
    # Sentiment must be inherited from SentimentMention.
    assert "sentiment" in fields


def test_mention_can_round_trip_with_sentiment() -> None:
    m = DatacenterCapexMention(
        speaker_id="spk_001",
        quote="we are pulling forward $2 billion of datacenter capex",
        sentiment=Sentiment(
            score=2,
            reason="explicit acceleration above plan with quantified amount",
            citations=["pulling forward $2 billion of datacenter capex"],
            confidence=4,
        ),
        direction="expanding",
        bottleneck=None,
        region="US",
        is_quantitative=True,
    )
    again = DatacenterCapexMention.model_validate_json(m.model_dump_json())
    assert again.sentiment.score == 2
    assert again.direction == "expanding"
    assert again.region == "US"
    assert again.is_quantitative is True


def test_direction_is_constrained_literal() -> None:
    """The Literal type must reject values outside the allowed set."""
    import pydantic

    try:
        DatacenterCapexMention(
            speaker_id="s",
            quote="q",
            sentiment=Sentiment(score=0, reason="r", confidence=2),
            direction="invalid_direction",  # type: ignore[arg-type]
        )
    except pydantic.ValidationError:
        return
    raise AssertionError(
        "DatacenterCapexMention.direction should reject invalid_direction"
    )
