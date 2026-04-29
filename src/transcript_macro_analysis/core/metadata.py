from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Iterable

if TYPE_CHECKING:
    import pandas as pd


class BaseMetadataResolver(ABC):
    """Resolve external metadata for a security (sector, country, market cap, ...)."""

    @abstractmethod
    def resolve(self, ric: str) -> dict[str, Any]:
        """Resolve metadata for a single security identifier.

        Args:
            ric: Refinitiv Instrument Code or equivalent symbol.

        Returns:
            Dictionary of metadata fields (e.g. ``{"sector": "Energy",
            "country": "US"}``). Missing fields should be omitted rather
            than set to None so callers can detect coverage.
        """


class BaseEventMetadataResolver(ABC):
    """Resolve event-level metadata: ``event_id → {company, ticker, sector, ...}``.

    Concrete implementations choose the storage backend (parquet snapshot,
    API, database, etc.); aggregators query through this ABC so they are
    insulated from the source.
    """

    @abstractmethod
    def resolve(self, event_id: str) -> dict[str, Any]:
        """Resolve metadata for one event.

        Args:
            event_id: Identifier of the event.

        Returns:
            Dictionary including at minimum the ``event_id`` key plus any
            attributes the source provides (``company_name``, ``ric``,
            ``isin``, ``gics_sector``, ``start_datetime``, ...).

        Raises:
            KeyError: If ``event_id`` is not present in the source.
        """

    @abstractmethod
    def list_event_ids(self) -> list[str]:
        """List every event id this resolver can serve.

        Returns:
            Sorted list of resolvable event ids.
        """

    def bulk_resolve(
        self, event_ids: Iterable[str] | None = None
    ) -> list[dict[str, Any]]:
        """Resolve metadata for many events at once.

        Args:
            event_ids: Optional iterable restricting which events to load.
                When omitted, all ids returned by :meth:`list_event_ids`
                are used.

        Returns:
            List of metadata dicts in the order requested.
        """
        ids = list(event_ids) if event_ids is not None else self.list_event_ids()
        return [self.resolve(eid) for eid in ids]

    def to_dataframe(self) -> "pd.DataFrame":
        """Return all event metadata as a flat DataFrame.

        The default implementation materialises every event via
        :meth:`bulk_resolve`; subclasses backed by a tabular cache may
        override for efficiency.

        Returns:
            DataFrame with one row per event. Includes an ``event_id``
            column.
        """
        import pandas as pd

        return pd.DataFrame(self.bulk_resolve())
