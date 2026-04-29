from pathlib import Path
from typing import Any

import pandas as pd

from ..core.metadata import BaseEventMetadataResolver


class ParquetEventMetadataResolver(BaseEventMetadataResolver):
    """Read pre-built event metadata from a single parquet file.

    The parquet must include an ``event_id`` column; all other columns
    become resolved metadata fields. The DataFrame is loaded once on
    first access and held in memory for subsequent calls.
    """

    def __init__(self, path: Path | str) -> None:
        """Configure the resolver with the path to read from.

        Args:
            path: Filesystem path to the parquet file. The file is read
                lazily on the first :meth:`resolve` /
                :meth:`list_event_ids` / :meth:`to_dataframe` call.
        """
        self.path = Path(path)
        self._df: pd.DataFrame | None = None
        self._index: dict[str, dict[str, Any]] | None = None

    def _load(self) -> pd.DataFrame:
        """Load and cache the parquet file.

        Returns:
            The cached DataFrame; reads from disk only on the first call.
        """
        if self._df is None:
            self._df = pd.read_parquet(self.path)
            if "event_id" not in self._df.columns:
                raise ValueError(
                    f"Parquet at {self.path} is missing required 'event_id' column."
                )
            self._df["event_id"] = self._df["event_id"].astype(str)
        return self._df

    def _build_index(self) -> dict[str, dict[str, Any]]:
        """Build (and cache) an event_id → record dict for fast resolve."""
        if self._index is None:
            df = self._load()
            self._index = {row["event_id"]: row.to_dict() for _, row in df.iterrows()}
        return self._index

    def resolve(self, event_id: str) -> dict[str, Any]:
        """Return the metadata row for one event.

        Args:
            event_id: Identifier of the event.

        Returns:
            All non-event_id columns as a dict, plus the ``event_id``
            itself for round-trip convenience.

        Raises:
            KeyError: If ``event_id`` is not in the parquet.
        """
        index = self._build_index()
        if event_id not in index:
            raise KeyError(event_id)
        return dict(index[event_id])

    def list_event_ids(self) -> list[str]:
        """Return every event id present in the parquet.

        Returns:
            Sorted list of event ids.
        """
        return sorted(self._build_index().keys())

    def to_dataframe(self) -> pd.DataFrame:
        """Return the full metadata table.

        Returns:
            A copy of the cached DataFrame so callers may mutate it
            without affecting the resolver.
        """
        return self._load().copy()
