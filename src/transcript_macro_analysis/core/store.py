from abc import ABC, abstractmethod
from typing import Any

from .schema import BaseMention


class BaseStore(ABC):
    """Persistent store for extracted mentions, keyed by (event_id, topic).

    Implementations must remember which (event_id, topic) pairs have been
    processed even when zero mentions were produced, so callers can use
    :meth:`has` as a cache check before re-running the extractor.
    """

    @abstractmethod
    def has(self, event_id: str, topic: str) -> bool:
        """Check whether an event has already been processed for a topic.

        Args:
            event_id: Identifier of the source event.
            topic: Topic name (matches :attr:`BaseTopic.name`).

        Returns:
            True if the event was processed (even with zero mentions).
        """

    @abstractmethod
    def put(self, event_id: str, topic: str, mentions: list[BaseMention]) -> None:
        """Persist the mentions produced for one event/topic pair.

        Args:
            event_id: Identifier of the source event.
            topic: Topic name.
            mentions: Mentions to append; an empty list still records the
                event as processed so the cache check works correctly.
        """

    @abstractmethod
    def query(self, topic: str, **filters: Any) -> list[BaseMention]:
        """Return stored mentions for a topic, optionally filtered.

        Args:
            topic: Topic name to query.
            **filters: Equality filters applied to mention attributes
                (e.g. ``event_id="123"``).

        Returns:
            Mentions matching the filters. Empty list if nothing matches.
        """
