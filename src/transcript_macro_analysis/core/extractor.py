from abc import ABC, abstractmethod
from typing import Generic, Iterable, TypeVar

from loguru import logger

from .llm import BaseLLMClient
from .schema import BaseMention
from .store import BaseStore
from .topic import BaseTopic
from .types import HeadlineModel, TranscriptModel

M = TypeVar("M", bound=BaseMention)


class BaseExtractor(Generic[M], ABC):
    """Stage 1: extract topic-relevant mentions from one transcript at a time."""

    def __init__(
        self,
        llm: BaseLLMClient,
        topic: BaseTopic,
        store: BaseStore,
    ) -> None:
        """Wire an extractor to its three collaborators.

        Args:
            llm: The LLM client used to run structured-output calls.
            topic: The topic that defines the mention schema and prompt.
            store: The persistence layer used by :meth:`run` for caching
                and for writing extracted mentions.
        """
        self.llm = llm
        self.topic = topic
        self.store = store

    @abstractmethod
    def extract(self, transcript: TranscriptModel, headline: HeadlineModel) -> list[M]:
        """Extract all topic-relevant mentions from one transcript.

        Args:
            transcript: The full event transcript.
            headline: The matching event headline (company, date, etc.).

        Returns:
            List of mention instances. May be empty when nothing relevant
            was found.
        """

    def run(
        self,
        items: Iterable[tuple[TranscriptModel, HeadlineModel]],
        skip_cached: bool = True,
    ) -> None:
        """Run :meth:`extract` over many transcripts and persist results.

        Per-event progress, skips, and failures are logged via loguru
        (``DEBUG`` for cache skips, ``INFO`` for successes,
        ``ERROR`` with traceback for extraction failures). On failure the
        loop continues to the next event and the failing event is **not**
        recorded in the store, so a subsequent run will retry it.

        Args:
            items: Iterable of ``(transcript, headline)`` pairs to process.
            skip_cached: If True (the default), events already present in
                the store for this topic are skipped without invoking the
                LLM. Set to False to force re-extraction.
        """
        topic_name = self.topic.name
        for transcript, headline in items:
            event_id = str(headline.EventId)
            if skip_cached and self.store.has(event_id, topic_name):
                logger.debug("skip cached event_id={} topic={}", event_id, topic_name)
                continue
            try:
                mentions = self.extract(transcript, headline)
            except Exception:
                logger.exception(
                    "extract failed event_id={} topic={}", event_id, topic_name
                )
                continue
            self.store.put(event_id, topic_name, mentions)
            logger.info(
                "extracted event_id={} topic={} mentions={}",
                event_id,
                topic_name,
                len(mentions),
            )
