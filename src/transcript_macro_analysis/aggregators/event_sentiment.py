"""Reduce per-mention sentiments to one row per (event, topic).

Stage 1 emits citation-grounded :class:`SentimentMention` objects with
``score (-2..+2)`` and ``confidence (1..4)``. Stage 2 (this module)
collapses them to an event-level summary that retains both central
tendency *and* dispersion / salience signals — so downstream analysis
can distinguish a single confident management line from a contested
back-and-forth across the call.

Typical use::

    store = JsonlStore("data/extractions", registry={"pricing_power": PricingPowerMention})
    mentions = store.query("pricing_power")  # all events for this topic
    agg = EventSentimentAggregator(topic="pricing_power")
    by_event = agg.aggregate_by_event(mentions)
    df = agg.to_dataframe(by_event)
"""

from collections import Counter
from statistics import fmean, stdev
from typing import Any

import pandas as pd
from pydantic import Field

from ..core.aggregator import BaseAggregator
from ..core.schema import BaseAggregation
from ..core.sentiment import SentimentMention


class EventSentimentAggregation(BaseAggregation):
    """Per-event sentiment summary for one topic.

    The headline statistic is :attr:`weighted_score` (confidence-weighted
    mean), but always read it alongside :attr:`n_mentions` (salience),
    :attr:`score_std` (consensus vs. contention), and
    :attr:`signed_vote` (robust direction). A high weighted_score with
    n_mentions=1 is one quote, not a theme.
    """

    event_id: str
    topic: str
    n_mentions: int = Field(
        ...,
        description=(
            "Number of mentions aggregated. Salience signal — zero "
            "means the topic was not raised on this call."
        ),
    )
    weighted_score: float | None = Field(
        default=None,
        description=(
            "Confidence-weighted mean score: "
            "Σ(score × confidence) / Σ(confidence). None if n_mentions=0."
        ),
    )
    mean_score: float | None = Field(
        default=None,
        description=(
            "Unweighted mean score; sanity check vs weighted_score. "
            "None if n_mentions=0."
        ),
    )
    score_std: float | None = Field(
        default=None,
        description=(
            "Sample standard deviation of scores. Zero = unanimous, "
            "high = contested. None if n_mentions < 2."
        ),
    )
    signed_vote: int = Field(
        default=0,
        description=(
            "#(score >= 1) - #(score <= -1). Robust directional "
            "indicator that ignores neutral mentions."
        ),
    )
    mean_confidence: float | None = Field(
        default=None,
        description="Mean of mention confidences (1..4). None if n_mentions=0.",
    )
    n_quantitative: int = Field(
        default=0,
        description=(
            "Count of mentions whose schema reports "
            "``is_quantitative=True``. Zero if the topic has no "
            "such field."
        ),
    )
    score_distribution: dict[int, int] = Field(
        default_factory=lambda: {-2: 0, -1: 0, 0: 0, 1: 0, 2: 0},
        description=(
            "Histogram of scores: keys -2..+2, values are mention "
            "counts at that score. All five keys are always present."
        ),
    )


class EventSentimentAggregator(
    BaseAggregator[SentimentMention, EventSentimentAggregation]
):
    """Concrete :class:`BaseAggregator` producing per-event sentiment rows.

    The aggregator is bound to a single topic at construction so the
    output rows carry the topic name for downstream joins. Use
    :meth:`aggregate` for one event, :meth:`aggregate_by_event` for a
    full corpus, and :meth:`to_dataframe` for tabular analysis.
    """

    def __init__(self, topic: str) -> None:
        """Bind the aggregator to a topic name.

        Args:
            topic: Topic name stamped into each emitted aggregation.
                Should match :attr:`BaseTopic.name` for the topic
                whose mentions are being aggregated.
        """
        self.topic = topic

    def aggregate(
        self, mentions: list[SentimentMention], **context: Any
    ) -> EventSentimentAggregation:
        """Aggregate mentions for **one** event.

        Args:
            mentions: Mentions belonging to a single ``event_id``. May
                be empty if the event was processed but yielded no
                topic-relevant statements (in that case ``event_id``
                must be supplied via context).
            **context: Recognised keys:

                * ``event_id`` (str): event id to stamp into the
                  result. Required when ``mentions`` is empty;
                  optional otherwise (inferred from mentions). When
                  supplied alongside non-empty mentions it must match
                  the mentions' shared ``event_id``.

        Returns:
            An :class:`EventSentimentAggregation` with central
            tendency, dispersion, salience, and a full score
            histogram.

        Raises:
            ValueError: if mentions span more than one ``event_id``,
                if a context ``event_id`` conflicts with the mentions',
                or if mentions is empty without a context override.
        """
        event_id = self._resolve_event_id(mentions, context.get("event_id"))
        n = len(mentions)
        empty_dist = {-2: 0, -1: 0, 0: 0, 1: 0, 2: 0}
        if n == 0:
            return EventSentimentAggregation(
                event_id=event_id,
                topic=self.topic,
                n_mentions=0,
                score_distribution=empty_dist,
            )

        scores = [m.sentiment.score for m in mentions]
        confs = [m.sentiment.confidence for m in mentions]
        score_counter = Counter(scores)

        return EventSentimentAggregation(
            event_id=event_id,
            topic=self.topic,
            n_mentions=n,
            weighted_score=sum(s * c for s, c in zip(scores, confs)) / sum(confs),
            mean_score=fmean(scores),
            score_std=stdev(scores) if n >= 2 else None,
            signed_vote=sum(1 for s in scores if s >= 1)
            - sum(1 for s in scores if s <= -1),
            mean_confidence=fmean(confs),
            n_quantitative=sum(
                1 for m in mentions if getattr(m, "is_quantitative", False)
            ),
            score_distribution={k: score_counter.get(k, 0) for k in range(-2, 3)},
        )

    def aggregate_by_event(
        self, mentions: list[SentimentMention]
    ) -> dict[str, EventSentimentAggregation]:
        """Group mentions by ``event_id`` and aggregate each group.

        Args:
            mentions: All mentions for ONE topic across many events.
                Every mention must have a non-None ``event_id``.

        Returns:
            Mapping from ``event_id`` to its aggregation.

        Raises:
            ValueError: if any mention has ``event_id=None``.
        """
        groups: dict[str, list[SentimentMention]] = {}
        for m in mentions:
            if m.event_id is None:
                raise ValueError(
                    "aggregate_by_event() requires mentions with stamped event_id; "
                    "got a mention with event_id=None"
                )
            groups.setdefault(m.event_id, []).append(m)
        return {eid: self.aggregate(ms) for eid, ms in groups.items()}

    def to_dataframe(
        self,
        aggregations: (
            dict[str, EventSentimentAggregation] | list[EventSentimentAggregation]
        ),
    ) -> pd.DataFrame:
        """Render aggregations as a tabular DataFrame.

        Args:
            aggregations: Output of :meth:`aggregate_by_event` (dict)
                or a list of aggregations.

        Returns:
            DataFrame indexed by ``event_id`` with one column per
            scalar field of :class:`EventSentimentAggregation`. The
            ``score_distribution`` mapping is spread into five
            columns named ``score_dist_-2`` … ``score_dist_+2`` so
            the result is easy to join with metadata or plot.
        """
        aggs = (
            list(aggregations.values())
            if isinstance(aggregations, dict)
            else list(aggregations)
        )
        rows: list[dict[str, Any]] = []
        for a in aggs:
            row = a.model_dump()
            dist = row.pop("score_distribution")
            for k in range(-2, 3):
                row[f"score_dist_{k:+d}"] = dist.get(k, 0)
            rows.append(row)
        df = pd.DataFrame(rows)
        if not df.empty:
            df = df.set_index("event_id")
        return df

    @staticmethod
    def _resolve_event_id(
        mentions: list[SentimentMention], context_event_id: str | None
    ) -> str:
        """Return the event_id implied by mentions and context.

        Args:
            mentions: Mentions passed to :meth:`aggregate`.
            context_event_id: Override from the ``event_id`` keyword.

        Returns:
            The single event_id all mentions share, or the override.

        Raises:
            ValueError: if mentions span multiple event_ids, the
                override conflicts with the mentions, or both are
                missing.
        """
        mention_ids = {m.event_id for m in mentions if m.event_id is not None}
        if context_event_id is None:
            if len(mention_ids) == 0:
                raise ValueError(
                    "aggregate() requires either mentions with stamped "
                    "event_id or an explicit event_id keyword"
                )
            if len(mention_ids) > 1:
                raise ValueError(
                    f"mentions span multiple event_ids: {sorted(mention_ids)}"
                )
            return mention_ids.pop()
        if mention_ids and mention_ids != {context_event_id}:
            raise ValueError(
                f"context event_id={context_event_id!r} conflicts with "
                f"mentions' event_ids: {sorted(mention_ids)}"
            )
        return context_event_id
