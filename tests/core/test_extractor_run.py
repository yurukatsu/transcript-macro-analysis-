"""Tests for the cache-aware ``BaseExtractor.run`` driver."""

from pathlib import Path
from typing import Any

from transcript_macro_analysis.core.extractor import BaseExtractor
from transcript_macro_analysis.core.schema import BaseMention
from transcript_macro_analysis.core.topic import BaseTopic
from transcript_macro_analysis.stores.jsonl_store import JsonlStore

from ..conftest import FakeLLMClient, make_headline, make_transcript


class _Mention(BaseMention):
    pass


class _Topic(BaseTopic):
    name = "topic_run"
    description = "for run() tests"
    mention_schema = _Mention

    def build_extraction_prompt(
        self, section_text: str, context: dict[str, Any]
    ) -> str:
        return "p"


class _RecordingExtractor(BaseExtractor[_Mention]):
    """Extractor that records the events it actually processes."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.calls: list[str] = []

    def extract(self, transcript: Any, headline: Any) -> list[_Mention]:
        eid = str(headline.EventId)
        self.calls.append(eid)
        # The contract for BaseExtractor.extract is to return mentions with
        # event_id (and any section metadata) already stamped — see
        # SectionLevelExtractor for the canonical implementation.
        return [_Mention(event_id=eid, speaker_id="s", quote=f"q for {eid}")]


def _pair(event_id: int) -> tuple[Any, Any]:
    return make_transcript(event_id=str(event_id)), make_headline(event_id=event_id)


def test_run_writes_one_jsonl_line_per_extracted_mention(tmp_path: Path) -> None:
    topic = _Topic()
    store = JsonlStore(tmp_path, registry={topic.name: _Mention})
    extractor = _RecordingExtractor(llm=FakeLLMClient(), topic=topic, store=store)

    extractor.run([_pair(1), _pair(2)])

    assert extractor.calls == ["1", "2"]
    assert {m.event_id for m in store.query(topic.name)} == {"1", "2"}


def test_run_skips_already_processed_events_by_default(tmp_path: Path) -> None:
    topic = _Topic()
    store = JsonlStore(tmp_path, registry={topic.name: _Mention})
    extractor = _RecordingExtractor(llm=FakeLLMClient(), topic=topic, store=store)

    extractor.run([_pair(1), _pair(2)])
    extractor.run([_pair(1), _pair(2), _pair(3)])

    # Event 1 and 2 should be skipped on the second run; event 3 is new.
    assert extractor.calls == ["1", "2", "3"]


def test_run_skip_cached_false_re_extracts(tmp_path: Path) -> None:
    topic = _Topic()
    store = JsonlStore(tmp_path, registry={topic.name: _Mention})
    extractor = _RecordingExtractor(llm=FakeLLMClient(), topic=topic, store=store)

    extractor.run([_pair(1)])
    extractor.run([_pair(1)], skip_cached=False)

    assert extractor.calls == ["1", "1"]


def test_run_continues_after_extract_failure_and_does_not_cache_failure(
    tmp_path: Path,
) -> None:
    """A single extraction error must not abort a multi-event run.

    The failing event must NOT be marked processed so a subsequent run
    will retry it — otherwise transient LLM failures would silently
    drop transcripts from the corpus.
    """
    topic = _Topic()
    store = JsonlStore(tmp_path, registry={topic.name: _Mention})

    class _PartiallyFailingExtractor(_RecordingExtractor):
        def extract(self, transcript: Any, headline: Any) -> list[_Mention]:
            eid = str(headline.EventId)
            self.calls.append(eid)
            if eid == "2":
                raise RuntimeError("simulated LLM failure")
            return [_Mention(event_id=eid, speaker_id="s", quote=f"q for {eid}")]

    extractor = _PartiallyFailingExtractor(
        llm=FakeLLMClient(), topic=topic, store=store
    )
    extractor.run([_pair(1), _pair(2), _pair(3)])

    # All three were attempted; the failure did not abort the loop.
    assert extractor.calls == ["1", "2", "3"]
    # Successful events were persisted; the failing one was NOT marked
    # processed, so a re-run would retry it.
    assert store.has("1", topic.name) is True
    assert store.has("2", topic.name) is False
    assert store.has("3", topic.name) is True
