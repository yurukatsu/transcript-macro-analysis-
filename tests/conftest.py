"""Shared pytest fixtures and helpers."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable

import pytest
from lsegkd.api.services.street_events.methods._get_event_headlines import (
    DurationModel,
    EventHeadlineModel,
    OrganizationModel,
)
from lsegkd.xml.transcript import (
    Episode,
    EventTranscript,
    Section,
    Speaker,
    Transcript,
    Turn,
    UtteranceSegment,
)
from pydantic import BaseModel

from transcript_macro_analysis.core.llm import BaseLLMClient


class FakeLLMClient(BaseLLMClient):
    """LLM client that returns pre-canned, in-order responses.

    Tests construct a queue of objects (or callables that build them) and
    each call to :meth:`structured_call` pops the next response. Records
    every prompt for later assertion.
    """

    def __init__(
        self,
        responses: Iterable[Any] | None = None,
    ) -> None:
        """Initialise the fake.

        Args:
            responses: Ordered iterable of canned responses. Each entry is
                either a Pydantic instance to return verbatim, or a
                callable accepting ``(prompt, schema)`` and returning a
                Pydantic instance.
        """
        self._responses = list(responses or [])
        self.calls: list[tuple[str, type[BaseModel]]] = []

    def structured_call(self, prompt: str, schema: type) -> Any:
        """Return the next canned response, recording the prompt.

        Args:
            prompt: Forwarded prompt text (recorded for assertions).
            schema: Pydantic schema requested by the caller.

        Returns:
            The next response from the queue.

        Raises:
            AssertionError: If the queue is exhausted.
        """
        self.calls.append((prompt, schema))
        assert self._responses, (
            f"FakeLLMClient ran out of canned responses (call #{len(self.calls)})"
        )
        nxt = self._responses.pop(0)
        if callable(nxt):
            return nxt(prompt, schema)
        return nxt


def make_speaker(
    sid: str,
    *,
    first_name: str | None = None,
    last_name: str | None = None,
    company_name: str | None = None,
    position: str | None = None,
) -> Speaker:
    """Build a minimal :class:`Speaker` for fixtures.

    Args:
        sid: Speaker id used as the dictionary key in the transcript.
        first_name: Optional given name.
        last_name: Optional family name.
        company_name: Optional employer.
        position: Optional role/title.

    Returns:
        A populated :class:`Speaker`.
    """
    return Speaker(
        id=sid,
        first_name=first_name,
        last_name=last_name,
        company_name=company_name,
        position=position,
    )


def make_section(
    *,
    type: str | None = "report",
    name: str | None = "presentation",
    turns: Iterable[tuple[str, list[str]]],
) -> Section:
    """Build a :class:`Section` from a list of ``(speaker_id, [utterances])``.

    Args:
        type: Section type (e.g. ``"report"``).
        name: Section name (e.g. ``"presentation"``, ``"q-and-a"``).
        turns: Iterable of ``(speaker_id, [text, ...])`` tuples; each
            text becomes one :class:`UtteranceSegment`.

    Returns:
        A populated :class:`Section`.
    """
    built_turns = [
        Turn(
            speaker_id=sid,
            segments=[UtteranceSegment(text=t) for t in texts],
        )
        for sid, texts in turns
    ]
    return Section(type=type, name=name, turns=built_turns)


def make_transcript(
    *,
    event_id: str = "TEST-1",
    speakers: dict[str, Speaker] | None = None,
    sections: Iterable[Section] = (),
) -> EventTranscript:
    """Build a minimal :class:`EventTranscript`.

    Args:
        event_id: Event identifier.
        speakers: Map of speaker id to :class:`Speaker`. Defaults to an
            empty dict.
        sections: Iterable of pre-built :class:`Section` objects.

    Returns:
        A populated :class:`EventTranscript`.
    """
    return EventTranscript(
        event_id=event_id,
        transcript=Transcript(
            speakers=dict(speakers or {}),
            episode=Episode(sections=list(sections)),
        ),
    )


def make_headline(
    *,
    event_id: int = 12345,
    company_name: str = "Test Co",
    event_type: str = "EarningsCallsAndPresentations",
    country_code: str = "US",
    start: datetime | None = None,
) -> EventHeadlineModel:
    """Build a minimal :class:`EventHeadlineModel`.

    Args:
        event_id: Numeric event id (lsegkd uses int here).
        company_name: Organization name surfaced in the prompt context.
        event_type: Event type string.
        country_code: ISO country code.
        start: Event start; defaults to ``2026-01-01T13:00:00``.

    Returns:
        A populated :class:`EventHeadlineModel`.
    """
    start = start or datetime(2026, 1, 1, 13, 0, 0)
    return EventHeadlineModel(
        EventId=event_id,
        EventType=event_type,
        Name=f"Q1 2026 {company_name} Earnings Call",
        CountryCode=country_code,
        LastUpdate=start,
        Duration=DurationModel(
            StartDateTime=start,
            StartQualifier="DateTime",
            EndDateTime=start,
            EndQualifier="None",
            IsEstimate=False,
        ),
        Organization=OrganizationModel(Name=company_name),
        RsvpRequired=False,
    )


@pytest.fixture
def speakers() -> dict[str, Speaker]:
    """Two-speaker roster used across tests."""
    return {
        "spk_001": make_speaker(
            "spk_001",
            first_name="Alice",
            last_name="Anderson",
            company_name="Test Co",
            position="CFO",
        ),
        "spk_002": make_speaker(
            "spk_002",
            first_name="Bob",
            last_name="Brown",
            company_name="Big Bank",
            position="Analyst",
        ),
    }


@pytest.fixture
def transcript(speakers: dict[str, Speaker]) -> EventTranscript:
    """A two-section transcript: presentation + Q&A."""
    return make_transcript(
        speakers=speakers,
        sections=[
            make_section(
                type="report",
                name="presentation",
                turns=[
                    ("spk_001", ["Welcome.", "Fuel costs were up 10%."]),
                ],
            ),
            make_section(
                type="report",
                name="q-and-a",
                turns=[
                    ("spk_002", ["How are you handling fuel inflation?"]),
                    ("spk_001", ["We are passing it through within one quarter."]),
                ],
            ),
        ],
    )


@pytest.fixture
def headline() -> EventHeadlineModel:
    """Headline matching :func:`transcript`."""
    return make_headline(event_id=12345, company_name="Test Co")
