from typing import Any
from unittest.mock import MagicMock

from lsegkd.api.services.street_events.methods._get_event_headlines import (
    EventHeadlineModel,
)
from lsegkd.xml.transcript import EventTranscript

from transcript_macro_analysis.core.schema import BaseMention
from transcript_macro_analysis.core.topic import BaseTopic
from transcript_macro_analysis.extractors.transcript_extractor import (
    TranscriptLevelExtractor,
)

from ..conftest import FakeLLMClient, make_section, make_speaker, make_transcript


class _Mention(BaseMention):
    """Trivial mention subclass used by these tests."""


class _Topic(BaseTopic):
    name = "topic_t"
    description = "transcript-level extractor test topic"
    mention_schema = _Mention

    def __init__(self) -> None:
        self.last_section_text: str | None = None

    def build_extraction_prompt(
        self, section_text: str, context: dict[str, Any]
    ) -> str:
        # Capture so tests can inspect the rendered body.
        self.last_section_text = section_text
        return f"PROMPT::{section_text}"


def _wrap(topic: _Topic, *mentions: _Mention) -> Any:
    """Build the dynamically-generated MentionList instance for a topic."""
    return topic.mention_list_schema(mentions=list(mentions))


def test_extract_makes_exactly_one_llm_call(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    """The defining property: one transcript = one LLM call."""
    topic = _Topic()
    llm = FakeLLMClient(responses=[_wrap(topic)])
    store = MagicMock()
    extractor = TranscriptLevelExtractor(llm=llm, topic=topic, store=store)

    extractor.extract(transcript, headline)

    assert len(llm.calls) == 1


def test_full_body_includes_section_markers_for_every_section(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    """The body sent to the LLM must mark each section so the model
    can attribute statements without losing structure."""
    topic = _Topic()
    llm = FakeLLMClient(responses=[_wrap(topic)])
    store = MagicMock()
    extractor = TranscriptLevelExtractor(llm=llm, topic=topic, store=store)

    extractor.extract(transcript, headline)

    body = topic.last_section_text or ""
    assert "=== Section: report / presentation ===" in body
    assert "=== Section: report / q-and-a ===" in body


def test_attribute_quote_finds_originating_section(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    """A mention whose quote appears in q-and-a must be stamped accordingly."""
    topic = _Topic()
    llm = FakeLLMClient(
        responses=[
            _wrap(
                topic,
                _Mention(
                    speaker_id="spk_001",
                    quote="passing it through within one quarter",
                ),
            )
        ]
    )
    store = MagicMock()
    extractor = TranscriptLevelExtractor(llm=llm, topic=topic, store=store)

    [mention] = extractor.extract(transcript, headline)

    assert mention.event_id == "12345"
    assert mention.section_name == "q-and-a"
    assert mention.section_type == "report"


def test_attribute_quote_falls_back_to_none_when_quote_not_found(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    """Defensive: if the LLM hallucinated a non-verbatim quote, section
    attribution is None rather than wrongly assigned."""
    topic = _Topic()
    llm = FakeLLMClient(
        responses=[
            _wrap(
                topic,
                _Mention(speaker_id="spk_001", quote="something not in the text"),
            )
        ]
    )
    store = MagicMock()
    extractor = TranscriptLevelExtractor(llm=llm, topic=topic, store=store)

    [mention] = extractor.extract(transcript, headline)

    assert mention.section_name is None
    assert mention.section_type is None


def test_build_prompt_returns_string_without_invoking_llm(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    """build_prompt is callable for inspection without LLM/store wired."""
    topic = _Topic()

    prompt = TranscriptLevelExtractor.build_prompt(topic, transcript, headline)

    assert isinstance(prompt, str)
    assert "=== Section: report / presentation ===" in prompt
    assert "=== Section: report / q-and-a ===" in prompt


def test_extract_returns_empty_when_llm_returns_no_mentions(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    topic = _Topic()
    llm = FakeLLMClient(responses=[_wrap(topic)])
    store = MagicMock()
    extractor = TranscriptLevelExtractor(llm=llm, topic=topic, store=store)

    assert extractor.extract(transcript, headline) == []


def test_render_full_body_skips_empty_sections(
    headline: EventHeadlineModel,
) -> None:
    """Sections with no rendered text must not produce empty headers."""
    transcript = make_transcript(
        speakers={"spk_001": make_speaker("spk_001")},
        sections=[
            make_section(turns=[]),  # empty
            make_section(
                type="report",
                name="presentation",
                turns=[("spk_001", ["the only line"])],
            ),
        ],
    )
    body = TranscriptLevelExtractor._render_full_body(transcript)

    assert body.count("=== Section:") == 1
    assert "the only line" in body
