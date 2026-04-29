from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from .schema import BaseAggregation, BaseMention

M = TypeVar("M", bound=BaseMention)
A = TypeVar("A", bound=BaseAggregation)


class BaseAggregator(Generic[M, A], ABC):
    """Stage 2: cross-transcript aggregation of extracted mentions."""

    @abstractmethod
    def aggregate(self, mentions: list[M], **context: Any) -> A:
        """Combine extracted mentions into a topic-level summary.

        Args:
            mentions: All mentions produced by Stage 1 for this topic.
            **context: Optional aggregation parameters (e.g. metadata
                tables, time windows, sector filters). Concrete
                aggregators document their accepted keys.

        Returns:
            An aggregation instance of the topic's
            :class:`BaseAggregation` subclass.
        """
