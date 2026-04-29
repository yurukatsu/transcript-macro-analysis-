import math

import pytest
from pydantic import BaseModel

from transcript_macro_analysis.aggregators.event_sentiment import (
    EventSentimentAggregation,
    EventSentimentAggregator,
)
from transcript_macro_analysis.core.sentiment import Sentiment, SentimentMention


class _QuantitativeMention(SentimentMention):
    """Test-only mention that exposes ``is_quantitative`` like real topic schemas."""

    is_quantitative: bool = False


def _mk(
    score: int,
    confidence: int,
    *,
    event_id: str = "evt1",
    is_quantitative: bool | None = None,
) -> SentimentMention:
    """Build a minimal mention for aggregator tests.

    Args:
        score: Sentiment score in [-2, +2].
        confidence: Confidence in [1, 4].
        event_id: Event id stamped on the mention.
        is_quantitative: If not None, build a mention subclass that
            carries the field; otherwise plain SentimentMention.

    Returns:
        A SentimentMention (or subclass) with a populated Sentiment.
    """
    sentiment = Sentiment(score=score, reason="r", confidence=confidence)
    if is_quantitative is None:
        return SentimentMention(
            event_id=event_id, speaker_id="s", quote="q", sentiment=sentiment
        )
    return _QuantitativeMention(
        event_id=event_id,
        speaker_id="s",
        quote="q",
        sentiment=sentiment,
        is_quantitative=is_quantitative,
    )


def test_aggregation_extends_base_aggregation() -> None:
    """The result schema must remain a Pydantic model usable in registries."""
    assert issubclass(EventSentimentAggregation, BaseModel)


def test_single_mention_collapses_to_that_score() -> None:
    """One mention: weighted, mean, and only-bin-of-distribution all agree."""
    agg = EventSentimentAggregator(topic="pricing_power")
    out = agg.aggregate([_mk(score=1, confidence=3)])
    assert out.event_id == "evt1"
    assert out.topic == "pricing_power"
    assert out.n_mentions == 1
    assert out.weighted_score == 1.0
    assert out.mean_score == 1.0
    assert out.score_std is None
    assert out.signed_vote == 1
    assert out.mean_confidence == 3.0
    assert out.score_distribution == {-2: 0, -1: 0, 0: 0, 1: 1, 2: 0}


def test_weighted_score_uses_confidence_weighting() -> None:
    """A high-conf +2 should pull the weighted_score above the unweighted mean."""
    agg = EventSentimentAggregator(topic="t")
    mentions = [_mk(score=2, confidence=4), _mk(score=0, confidence=1)]
    # weighted = (2*4 + 0*1) / (4+1) = 1.6 ; unweighted = 1.0
    out = agg.aggregate(mentions)
    assert math.isclose(out.weighted_score, 1.6)
    assert math.isclose(out.mean_score, 1.0)
    assert out.weighted_score > out.mean_score


def test_score_std_signals_consensus() -> None:
    """Unanimous -> std=0; split -> std>0."""
    agg = EventSentimentAggregator(topic="t")
    unanimous = agg.aggregate([_mk(1, 3), _mk(1, 3)])
    assert unanimous.score_std == 0
    split = agg.aggregate([_mk(2, 3), _mk(-2, 3)])
    assert split.score_std is not None and split.score_std > 0


def test_signed_vote_ignores_zero_mentions() -> None:
    """signed_vote = #(>=1) - #(<=-1); zero scores don't count."""
    agg = EventSentimentAggregator(topic="t")
    out = agg.aggregate([_mk(2, 4), _mk(1, 3), _mk(0, 2), _mk(-1, 4)])
    assert out.signed_vote == 1  # 2 positives - 1 negative


def test_score_distribution_always_has_all_five_keys() -> None:
    """Even bins with zero count must be present so downstream wide-format works."""
    agg = EventSentimentAggregator(topic="t")
    out = agg.aggregate([_mk(2, 4), _mk(2, 3)])
    assert out.score_distribution == {-2: 0, -1: 0, 0: 0, 1: 0, 2: 2}


def test_n_quantitative_counts_attribute() -> None:
    """Mentions whose schema exposes is_quantitative=True increment the counter."""
    agg = EventSentimentAggregator(topic="t")
    mentions = [
        _mk(2, 4, is_quantitative=True),
        _mk(1, 3, is_quantitative=False),
        _mk(0, 2, is_quantitative=True),
    ]
    out = agg.aggregate(mentions)
    assert out.n_quantitative == 2


def test_n_quantitative_zero_when_attribute_absent() -> None:
    """Plain SentimentMention has no is_quantitative — counter stays at 0."""
    agg = EventSentimentAggregator(topic="t")
    out = agg.aggregate([_mk(1, 3), _mk(2, 4)])
    assert out.n_quantitative == 0


def test_empty_mentions_with_event_id_returns_zero_row() -> None:
    """Processed-but-empty events must still produce a row (salience=0)."""
    agg = EventSentimentAggregator(topic="t")
    out = agg.aggregate([], event_id="evt_empty")
    assert out.event_id == "evt_empty"
    assert out.n_mentions == 0
    assert out.weighted_score is None
    assert out.mean_score is None
    assert out.score_std is None
    assert out.signed_vote == 0
    assert out.score_distribution == {-2: 0, -1: 0, 0: 0, 1: 0, 2: 0}


def test_empty_mentions_without_event_id_raises() -> None:
    """Otherwise we'd silently emit an aggregation row with no event identity."""
    agg = EventSentimentAggregator(topic="t")
    with pytest.raises(ValueError, match="event_id"):
        agg.aggregate([])


def test_mixed_event_ids_in_mentions_raises() -> None:
    """Catch caller bugs that mix events into one aggregate() call."""
    agg = EventSentimentAggregator(topic="t")
    with pytest.raises(ValueError, match="multiple event_ids"):
        agg.aggregate([_mk(1, 3, event_id="a"), _mk(2, 4, event_id="b")])


def test_context_event_id_must_match_mentions() -> None:
    """An override that contradicts the data is almost always a bug."""
    agg = EventSentimentAggregator(topic="t")
    with pytest.raises(ValueError, match="conflicts"):
        agg.aggregate([_mk(1, 3, event_id="a")], event_id="b")


def test_context_event_id_matching_mentions_is_accepted() -> None:
    """Passing event_id explicitly when it matches is a valid no-op override."""
    agg = EventSentimentAggregator(topic="t")
    out = agg.aggregate([_mk(1, 3, event_id="a")], event_id="a")
    assert out.event_id == "a"


def test_aggregate_by_event_groups_by_event_id() -> None:
    """Cross-event input is split into one aggregation per event."""
    agg = EventSentimentAggregator(topic="t")
    mentions = [
        _mk(2, 4, event_id="evt1"),
        _mk(0, 2, event_id="evt1"),
        _mk(-1, 3, event_id="evt2"),
    ]
    grouped = agg.aggregate_by_event(mentions)
    assert set(grouped.keys()) == {"evt1", "evt2"}
    assert grouped["evt1"].n_mentions == 2
    assert grouped["evt2"].n_mentions == 1
    assert grouped["evt2"].mean_score == -1.0


def test_aggregate_by_event_rejects_unstamped_mentions() -> None:
    """Mentions without event_id are programming errors here."""
    agg = EventSentimentAggregator(topic="t")
    bad = SentimentMention(
        speaker_id="s",
        quote="q",
        sentiment=Sentiment(score=0, reason="r", confidence=2),
    )
    with pytest.raises(ValueError, match="event_id=None"):
        agg.aggregate_by_event([bad])


def test_to_dataframe_one_row_per_event() -> None:
    """DataFrame has event_id index and spreads score_distribution into columns."""
    agg = EventSentimentAggregator(topic="t")
    mentions = [_mk(2, 4, event_id="evt1"), _mk(-1, 3, event_id="evt2")]
    df = agg.to_dataframe(agg.aggregate_by_event(mentions))
    assert df.index.name == "event_id"
    assert set(df.index) == {"evt1", "evt2"}
    assert df.loc["evt1", "weighted_score"] == 2.0
    # All five distribution columns present (wide-format friendly).
    for k in range(-2, 3):
        assert f"score_dist_{k:+d}" in df.columns
    assert df.loc["evt1", "score_dist_+2"] == 1
    assert df.loc["evt2", "score_dist_-1"] == 1


def test_to_dataframe_accepts_list_input() -> None:
    """Both dict (from aggregate_by_event) and list inputs render."""
    agg = EventSentimentAggregator(topic="t")
    aggs = [agg.aggregate([_mk(1, 3, event_id="evt1")])]
    df = agg.to_dataframe(aggs)
    assert df.index.tolist() == ["evt1"]


def test_to_dataframe_empty_input_returns_empty_frame() -> None:
    """No aggregations -> empty frame, no crash on set_index."""
    agg = EventSentimentAggregator(topic="t")
    df = agg.to_dataframe([])
    assert df.empty
