"""Tests for the shared rendering helpers in extractors/_render.py."""

from transcript_macro_analysis.extractors._render import (
    build_event_context,
    render_full_roster,
    render_roster,
    render_section,
    speaker_label,
)

from ..conftest import make_headline, make_section, make_speaker


def test_render_section_emits_speaker_id_prefixed_lines() -> None:
    section = make_section(
        type="report",
        name="q-and-a",
        turns=[
            ("spk_001", ["Hello.", "World."]),
            ("spk_002", ["Reply."]),
        ],
    )
    assert render_section(section) == "[spk_001] Hello. World.\n[spk_002] Reply."


def test_render_section_skips_empty_turns() -> None:
    section = make_section(
        turns=[
            ("spk_001", []),  # no segments
            ("spk_002", ["only this matters"]),
        ],
    )
    assert render_section(section) == "[spk_002] only this matters"


def test_render_roster_uses_first_appearance_order() -> None:
    speakers = {
        "spk_002": make_speaker("spk_002", first_name="B"),
        "spk_001": make_speaker("spk_001", first_name="A"),
    }
    section = make_section(
        turns=[("spk_002", ["x"]), ("spk_001", ["y"]), ("spk_002", ["z"])]
    )

    lines = render_roster(section, speakers).splitlines()
    assert lines[0].startswith("  - spk_002")
    assert lines[1].startswith("  - spk_001")
    assert len(lines) == 2  # de-duped


def test_render_full_roster_lists_every_speaker_in_id_order() -> None:
    speakers = {
        "spk_002": make_speaker("spk_002", first_name="B"),
        "spk_001": make_speaker("spk_001", first_name="A"),
    }
    lines = render_full_roster(speakers).splitlines()
    assert lines == ["  - spk_001: A", "  - spk_002: B"]


def test_render_full_roster_handles_unknown_speaker() -> None:
    """Speakers map may have entries with no name fields populated."""
    speakers = {"spk_001": make_speaker("spk_001")}  # no name set
    assert render_full_roster(speakers) == "  - spk_001"


def test_speaker_label_combines_name_and_position() -> None:
    sp = make_speaker(
        "spk_001",
        first_name="Alice",
        last_name="Anderson",
        company_name="Test Co",
        position="CFO",
    )
    assert speaker_label(sp) == "Alice Anderson (CFO, Test Co)"


def test_speaker_label_handles_partial_info() -> None:
    sp_name_only = make_speaker("s", first_name="Alice")
    assert speaker_label(sp_name_only) == "Alice"

    sp_position_only = make_speaker("s", position="CEO")
    assert speaker_label(sp_position_only) == "CEO"

    assert speaker_label(None) == ""


def test_build_event_context_extracts_headline_fields() -> None:
    headline = make_headline(event_id=42, company_name="Acme")
    ctx = build_event_context(headline)

    assert ctx["event_id"] == "42"
    assert ctx["company_name"] == "Acme"
    assert ctx["start_datetime"] == "2026-01-01T13:00:00"
    assert ctx["country_code"] == "US"
