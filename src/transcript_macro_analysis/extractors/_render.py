"""Shared rendering helpers used by extractor implementations.

These functions translate :mod:`lsegkd` transcript objects into the
``[speaker_id] text`` line format and the prompt-context dict that
topics consume. Pulled into a private module so multiple extractors
(``SectionLevelExtractor``, ``TranscriptLevelExtractor``, ...) can
share them without subclassing.
"""

from typing import Any

from ..core.types import HeadlineModel


def speaker_label(speaker: Any) -> str:
    """Format a speaker's display label.

    Args:
        speaker: A :class:`lsegkd.xml.transcript.Speaker` or None.

    Returns:
        ``"First Last (Position, Company)"`` when both name and
        position/company are known; the available subset otherwise;
        empty string when ``speaker`` is None.
    """
    if speaker is None:
        return ""
    first = getattr(speaker, "first_name", None)
    last = getattr(speaker, "last_name", None)
    name = " ".join(p for p in (first, last) if p)
    position = getattr(speaker, "position", None)
    company = getattr(speaker, "company_name", None)
    suffix = ", ".join(p for p in (position, company) if p)
    if name and suffix:
        return f"{name} ({suffix})"
    return name or suffix


def render_section(section: Any) -> str:
    """Flatten one section's turns into ``[speaker_id] text`` lines.

    Args:
        section: A ``Section`` object with ``turns`` containing
            ``segments`` of utterance text.

    Returns:
        Newline-joined dialogue text. Empty turns are skipped.
    """
    lines: list[str] = []
    for turn in section.turns:
        text = " ".join(seg.text for seg in turn.segments if seg.text)
        if not text:
            continue
        lines.append(f"[{turn.speaker_id}] {text}")
    return "\n".join(lines)


def render_roster(section: Any, speakers: dict[str, Any]) -> str:
    """Render a roster of speakers appearing in a single section.

    Args:
        section: A ``Section`` whose turns carry ``speaker_id`` values.
        speakers: Master speaker map from the transcript root.

    Returns:
        Indented multi-line string mapping speaker ids to display
        labels, in first-appearance order within the section.
    """
    seen: set[str] = set()
    ordered_ids: list[str] = []
    for turn in section.turns:
        if turn.speaker_id not in seen:
            seen.add(turn.speaker_id)
            ordered_ids.append(turn.speaker_id)
    return _render_id_list(ordered_ids, speakers)


def render_full_roster(speakers: dict[str, Any]) -> str:
    """Render the full speakers map as a roster.

    Args:
        speakers: Master speaker map from the transcript root.

    Returns:
        Indented multi-line string mapping every speaker id to its
        display label, in id-sorted order. Used by transcript-level
        extractors that present all sections in a single prompt.
    """
    return _render_id_list(sorted(speakers.keys()), speakers)


def _render_id_list(ids: list[str], speakers: dict[str, Any]) -> str:
    """Render speaker id list with labels, one per line.

    Args:
        ids: Ordered speaker ids to render.
        speakers: Master speaker map.

    Returns:
        Indented multi-line string mapping each id to its label.
    """
    lines: list[str] = []
    for sid in ids:
        sp = speakers.get(sid)
        label = speaker_label(sp)
        lines.append(f"  - {sid}: {label}" if label else f"  - {sid}")
    return "\n".join(lines)


def build_event_context(headline: HeadlineModel) -> dict[str, Any]:
    """Build the event-level half of the prompt context.

    Args:
        headline: The event headline to extract metadata from.

    Returns:
        Dict with ``event_id``, ``event_type``, ``event_name``,
        ``country_code``, ``company_name``, ``start_datetime`` (any of
        which may be None when the headline does not provide them).
    """
    org = getattr(headline, "Organization", None)
    duration = getattr(headline, "Duration", None)
    start = getattr(duration, "StartDateTime", None) if duration else None
    return {
        "event_id": str(headline.EventId),
        "event_type": getattr(headline, "EventType", None),
        "event_name": getattr(headline, "Name", None),
        "country_code": getattr(headline, "CountryCode", None),
        "company_name": getattr(org, "Name", None) if org else None,
        "start_datetime": start.isoformat() if start else None,
    }
