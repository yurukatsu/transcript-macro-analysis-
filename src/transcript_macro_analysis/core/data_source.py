from abc import ABC, abstractmethod
from typing import Iterable, Iterator

from .types import HeadlineModel, TranscriptModel


class BaseDataSource(ABC):
    """Source for paired transcripts and headlines, addressed by event_id.

    Concrete subclasses choose the storage backend (local files, API, S3, ...).
    Callers normally use :meth:`iter_pairs` to feed an extractor.
    """

    @abstractmethod
    def list_event_ids(self) -> list[str]:
        """List every event id this source can fully serve.

        Returns:
            Sorted event ids for which BOTH a transcript and a headline
            are available.
        """

    @abstractmethod
    def load_transcript(self, event_id: str) -> TranscriptModel:
        """Load the transcript for one event.

        Args:
            event_id: Identifier of the event to load.

        Returns:
            The parsed transcript.
        """

    @abstractmethod
    def load_headline(self, event_id: str) -> HeadlineModel:
        """Load the headline for one event.

        Args:
            event_id: Identifier of the event to load.

        Returns:
            The parsed headline.
        """

    def load(self, event_id: str) -> tuple[TranscriptModel, HeadlineModel]:
        """Load both halves of an event in a single call.

        Args:
            event_id: Identifier of the event to load.

        Returns:
            Tuple of ``(transcript, headline)``.
        """
        return self.load_transcript(event_id), self.load_headline(event_id)

    def iter_pairs(
        self, event_ids: Iterable[str] | None = None
    ) -> Iterator[tuple[TranscriptModel, HeadlineModel]]:
        """Yield ``(transcript, headline)`` pairs for many events.

        Args:
            event_ids: Optional iterable restricting which events to load.
                When omitted, all ids returned by :meth:`list_event_ids`
                are used.

        Yields:
            Tuples of ``(transcript, headline)`` in the order requested.
        """
        ids = list(event_ids) if event_ids is not None else self.list_event_ids()
        for eid in ids:
            yield self.load(eid)
