from pathlib import Path
from typing import Any

from ..core.schema import BaseMention
from ..core.store import BaseStore


class JsonlStore(BaseStore):
    """Per-event JSONL layout: ``{root}/{topic}/{event_id}.jsonl``.

    Each event gets its own JSONL file. File presence answers cache
    lookups (no sidecar index needed); zero-mention events are recorded
    by writing an empty file.
    """

    def __init__(
        self,
        root: Path | str,
        registry: dict[str, type[BaseMention]],
    ) -> None:
        """Configure the store and ensure the root directory exists.

        Args:
            root: Directory where the per-topic subfolders will be written.
            registry: Mapping from topic name to the concrete
                :class:`BaseMention` subclass used for that topic. Required
                by :meth:`query` to deserialize stored lines.
        """
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.registry = registry

    def _topic_dir(self, topic: str) -> Path:
        """Return the directory holding all events for a topic.

        Args:
            topic: Topic name.

        Returns:
            Path to ``{root}/{topic}/``.
        """
        return self.root / topic

    def _event_path(self, event_id: str, topic: str) -> Path:
        """Return the JSONL path for one (event, topic) pair.

        Args:
            event_id: Identifier of the source event.
            topic: Topic name.

        Returns:
            Path to ``{root}/{topic}/{event_id}.jsonl``.
        """
        return self._topic_dir(topic) / f"{event_id}.jsonl"

    def has(self, event_id: str, topic: str) -> bool:
        """Check whether an event has already been processed for a topic.

        Args:
            event_id: Identifier of the source event.
            topic: Topic name.

        Returns:
            True if the per-event file exists (even when empty).
        """
        return self._event_path(event_id, topic).exists()

    def put(self, event_id: str, topic: str, mentions: list[BaseMention]) -> None:
        """Write all mentions for one event to its dedicated JSONL.

        The file is opened in write mode so re-runs replace prior content
        rather than appending; an empty file is created when ``mentions``
        is empty so :meth:`has` can detect zero-mention events.

        Args:
            event_id: Identifier of the source event.
            topic: Topic name.
            mentions: Mentions to persist; an empty list still creates the
                file as a "processed but empty" marker.
        """
        path = self._event_path(event_id, topic)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as f:
            for m in mentions:
                f.write(m.model_dump_json() + "\n")

    def query(self, topic: str, **filters: Any) -> list[BaseMention]:
        """Scan the topic directory and return matching mentions.

        When ``event_id`` is provided in ``filters``, only that event's
        file is read; otherwise every per-event file is loaded.

        Args:
            topic: Topic name to query. Must be present in the registry
                supplied at construction.
            **filters: Equality filters applied to mention attributes
                (e.g. ``event_id="123"``, ``section_type="q-and-a"``).

        Returns:
            Mentions matching every filter, in event-id then file order.
            Empty list when the topic directory does not yet exist or
            nothing matches.

        Raises:
            KeyError: If ``topic`` was not registered in the constructor.
        """
        topic_dir = self._topic_dir(topic)
        if not topic_dir.exists():
            return []
        if topic not in self.registry:
            raise KeyError(
                f"No mention schema registered for topic '{topic}'. "
                "Pass it via JsonlStore(registry={...})."
            )
        cls = self.registry[topic]

        if "event_id" in filters:
            paths: list[Path] = [self._event_path(filters["event_id"], topic)]
        else:
            paths = sorted(topic_dir.glob("*.jsonl"))

        out: list[BaseMention] = []
        for path in paths:
            if not path.exists():
                continue
            with path.open() as f:
                for line in f:
                    obj = cls.model_validate_json(line)
                    if all(getattr(obj, k, None) == v for k, v in filters.items()):
                        out.append(obj)
        return out

    def list_processed(self, topic: str) -> list[str]:
        """List event ids already processed for a topic.

        Args:
            topic: Topic name.

        Returns:
            Sorted list of event ids whose per-event file exists.
        """
        topic_dir = self._topic_dir(topic)
        if not topic_dir.exists():
            return []
        return sorted(p.stem for p in topic_dir.glob("*.jsonl"))
