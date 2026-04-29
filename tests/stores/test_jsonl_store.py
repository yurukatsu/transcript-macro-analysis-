from pathlib import Path

import pytest

from transcript_macro_analysis.core.schema import BaseMention
from transcript_macro_analysis.stores.jsonl_store import JsonlStore


class _Mention(BaseMention):
    """Trivial mention subclass used only by these tests."""

    extra: str | None = None


def _store(tmp_path: Path) -> JsonlStore:
    """Build a JsonlStore rooted at tmp_path with one registered topic."""
    return JsonlStore(tmp_path, registry={"topic_a": _Mention})


def test_has_returns_false_for_unseen_event(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.has("EVENT-1", "topic_a") is False


def test_put_then_query_round_trips_mentions(tmp_path: Path) -> None:
    store = _store(tmp_path)
    mentions = [
        _Mention(event_id="EVENT-1", speaker_id="spk_001", quote="hi", extra="x"),
        _Mention(event_id="EVENT-1", speaker_id="spk_002", quote="bye"),
    ]
    store.put("EVENT-1", "topic_a", mentions)

    loaded = store.query("topic_a")
    assert len(loaded) == 2
    assert {m.speaker_id for m in loaded} == {"spk_001", "spk_002"}
    assert next(m for m in loaded if m.speaker_id == "spk_001").extra == "x"


def test_query_filters_by_attribute(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put(
        "E1",
        "topic_a",
        [
            _Mention(event_id="E1", speaker_id="spk_001", quote="a"),
            _Mention(event_id="E1", speaker_id="spk_002", quote="b"),
        ],
    )
    out = store.query("topic_a", speaker_id="spk_001")
    assert len(out) == 1
    assert out[0].quote == "a"


def test_query_by_event_id_only_reads_that_event(tmp_path: Path) -> None:
    """Passing event_id in filters must short-circuit to the per-event file."""
    store = _store(tmp_path)
    store.put("E1", "topic_a", [_Mention(event_id="E1", speaker_id="s", quote="q1")])
    store.put("E2", "topic_a", [_Mention(event_id="E2", speaker_id="s", quote="q2")])

    out = store.query("topic_a", event_id="E2")
    assert len(out) == 1
    assert out[0].quote == "q2"


def test_zero_mention_event_still_marks_processed(tmp_path: Path) -> None:
    """An event that yields no mentions must still be cached as processed.

    Without this, BaseExtractor.run would re-invoke the LLM forever on
    transcripts that legitimately have nothing relevant to extract.
    """
    store = _store(tmp_path)
    store.put("EVENT-EMPTY", "topic_a", [])
    assert store.has("EVENT-EMPTY", "topic_a") is True
    assert store.query("topic_a") == []


def test_query_returns_empty_when_topic_dir_absent(tmp_path: Path) -> None:
    store = _store(tmp_path)
    assert store.query("topic_a") == []


def test_query_on_unregistered_topic_with_data_raises(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put("E1", "topic_a", [_Mention(event_id="E1", speaker_id="s", quote="q")])
    store.registry.pop("topic_a")
    with pytest.raises(KeyError):
        store.query("topic_a")


def test_processed_state_persists_across_instances(tmp_path: Path) -> None:
    s1 = _store(tmp_path)
    s1.put("E1", "topic_a", [])

    s2 = _store(tmp_path)
    assert s2.has("E1", "topic_a") is True


def test_put_overwrites_on_re_run(tmp_path: Path) -> None:
    """Re-running an event must replace the previous file, not append to it."""
    store = _store(tmp_path)
    store.put("E1", "topic_a", [_Mention(event_id="E1", speaker_id="s", quote="old")])
    store.put("E1", "topic_a", [_Mention(event_id="E1", speaker_id="s", quote="new")])

    out = store.query("topic_a")
    assert len(out) == 1
    assert out[0].quote == "new"


def test_list_processed_returns_event_ids(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.put("E1", "topic_a", [])
    store.put("E2", "topic_a", [_Mention(event_id="E2", speaker_id="s", quote="x")])

    assert store.list_processed("topic_a") == ["E1", "E2"]
    assert store.list_processed("topic_b") == []


def test_query_by_event_id_returns_empty_for_unprocessed_event(
    tmp_path: Path,
) -> None:
    """Querying a topic that exists but for an event that does not."""
    store = _store(tmp_path)
    store.put("E1", "topic_a", [_Mention(event_id="E1", speaker_id="s", quote="q")])

    assert store.query("topic_a", event_id="E_MISSING") == []


def test_per_event_files_layout(tmp_path: Path) -> None:
    """Each event must be persisted to its own JSONL inside the topic dir."""
    store = _store(tmp_path)
    store.put("E1", "topic_a", [_Mention(event_id="E1", speaker_id="s", quote="q")])
    store.put("E2", "topic_a", [])

    assert (tmp_path / "topic_a" / "E1.jsonl").exists()
    assert (tmp_path / "topic_a" / "E2.jsonl").exists()
    assert (tmp_path / "topic_a" / "E2.jsonl").read_text() == ""
