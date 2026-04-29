import json
from pathlib import Path

from transcript_macro_analysis.data_sources.json_file import JsonFileDataSource

from ..conftest import make_headline, make_transcript


def _populate(root: Path, event_id: str, *, transcript: bool, headline: bool) -> None:
    """Write transcript and/or headline JSON for one event under ``root``.

    Args:
        root: Directory containing the ``transcripts/`` and ``headlines/``
            subfolders.
        event_id: Filename stem for both halves.
        transcript: Whether to write the transcript file.
        headline: Whether to write the headline file.
    """
    if transcript:
        t_dir = root / "transcripts"
        t_dir.mkdir(parents=True, exist_ok=True)
        t = make_transcript(event_id=event_id)
        (t_dir / f"{event_id}.json").write_text(t.model_dump_json())
    if headline:
        h_dir = root / "headlines"
        h_dir.mkdir(parents=True, exist_ok=True)
        h = make_headline(event_id=int(event_id))
        (h_dir / f"{event_id}.json").write_text(h.model_dump_json())


def test_list_event_ids_intersects_directories(tmp_path: Path) -> None:
    """list_event_ids must skip events missing one half."""
    _populate(tmp_path, "1001", transcript=True, headline=True)
    _populate(tmp_path, "1002", transcript=True, headline=True)
    _populate(tmp_path, "9999", transcript=True, headline=False)
    _populate(tmp_path, "8888", transcript=False, headline=True)

    src = JsonFileDataSource(tmp_path)
    assert src.list_event_ids() == ["1001", "1002"]


def test_list_event_ids_empty_when_dirs_missing(tmp_path: Path) -> None:
    src = JsonFileDataSource(tmp_path)
    assert src.list_event_ids() == []


def test_load_round_trips_transcript_and_headline(tmp_path: Path) -> None:
    _populate(tmp_path, "1001", transcript=True, headline=True)
    src = JsonFileDataSource(tmp_path)

    transcript, headline = src.load("1001")

    assert transcript.event_id == "1001"
    assert headline.EventId == 1001


def test_iter_pairs_visits_all_listed_events(tmp_path: Path) -> None:
    _populate(tmp_path, "1001", transcript=True, headline=True)
    _populate(tmp_path, "1002", transcript=True, headline=True)
    src = JsonFileDataSource(tmp_path)

    pairs = list(src.iter_pairs())
    assert {h.EventId for _, h in pairs} == {1001, 1002}


def test_iter_pairs_respects_explicit_subset(tmp_path: Path) -> None:
    _populate(tmp_path, "1001", transcript=True, headline=True)
    _populate(tmp_path, "1002", transcript=True, headline=True)
    src = JsonFileDataSource(tmp_path)

    pairs = list(src.iter_pairs(["1002"]))
    assert len(pairs) == 1
    assert pairs[0][1].EventId == 1002


def test_custom_subdirectory_names(tmp_path: Path) -> None:
    """Subdirectory names should be configurable, not hardcoded."""
    (tmp_path / "t").mkdir()
    (tmp_path / "h").mkdir()
    (tmp_path / "t" / "1.json").write_text(
        make_transcript(event_id="1").model_dump_json()
    )
    (tmp_path / "h" / "1.json").write_text(make_headline(event_id=1).model_dump_json())

    src = JsonFileDataSource(tmp_path, transcripts_dir="t", headlines_dir="h")
    assert src.list_event_ids() == ["1"]
    json.loads((tmp_path / "t" / "1.json").read_text())  # sanity: file exists
