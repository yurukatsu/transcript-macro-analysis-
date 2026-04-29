import json
from pathlib import Path

from ..core.data_source import BaseDataSource
from ..core.types import HeadlineModel, TranscriptModel


class JsonFileDataSource(BaseDataSource):
    """Local-filesystem source: ``{root}/{transcripts_dir|headlines_dir}/{event_id}.json``.

    ``list_event_ids`` returns the intersection of the two directories so
    callers never iterate over an event that is missing one half.
    """

    def __init__(
        self,
        root: Path | str,
        transcripts_dir: str = "transcripts",
        headlines_dir: str = "headlines",
    ) -> None:
        """Configure the source with the directory layout to read from.

        Args:
            root: Root directory containing the two subdirectories.
            transcripts_dir: Subdirectory name for transcript JSONs.
            headlines_dir: Subdirectory name for headline JSONs.
        """
        self.root = Path(root)
        self.transcripts_dir = transcripts_dir
        self.headlines_dir = headlines_dir

    def _transcript_path(self, event_id: str) -> Path:
        """Return the on-disk path for a transcript JSON.

        Args:
            event_id: Identifier of the event.

        Returns:
            Path to ``{root}/{transcripts_dir}/{event_id}.json``.
        """
        return self.root / self.transcripts_dir / f"{event_id}.json"

    def _headline_path(self, event_id: str) -> Path:
        """Return the on-disk path for a headline JSON.

        Args:
            event_id: Identifier of the event.

        Returns:
            Path to ``{root}/{headlines_dir}/{event_id}.json``.
        """
        return self.root / self.headlines_dir / f"{event_id}.json"

    def list_event_ids(self) -> list[str]:
        """List event ids present in BOTH subdirectories.

        Returns:
            Sorted event ids (file stems) appearing in both
            ``transcripts_dir`` and ``headlines_dir``. Missing pairs are
            silently skipped.
        """
        t_dir = self.root / self.transcripts_dir
        h_dir = self.root / self.headlines_dir
        t_ids = {p.stem for p in t_dir.glob("*.json")} if t_dir.exists() else set()
        h_ids = {p.stem for p in h_dir.glob("*.json")} if h_dir.exists() else set()
        return sorted(t_ids & h_ids)

    def load_transcript(self, event_id: str) -> TranscriptModel:
        """Load and parse the transcript JSON for one event.

        Args:
            event_id: Identifier of the event to load.

        Returns:
            The parsed :class:`TranscriptModel`.
        """
        path = self._transcript_path(event_id)
        with path.open("r") as f:
            return TranscriptModel(**json.load(f))

    def load_headline(self, event_id: str) -> HeadlineModel:
        """Load and parse the headline JSON for one event.

        Args:
            event_id: Identifier of the event to load.

        Returns:
            The parsed :class:`HeadlineModel`.
        """
        path = self._headline_path(event_id)
        with path.open("r") as f:
            return HeadlineModel(**json.load(f))
