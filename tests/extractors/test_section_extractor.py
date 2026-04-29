from typing import Any
from unittest.mock import MagicMock

from lsegkd.api.services.street_events.methods._get_event_headlines import (
    EventHeadlineModel,
)
from lsegkd.xml.transcript import EventTranscript

from transcript_macro_analysis.core.schema import BaseMention
from transcript_macro_analysis.core.topic import BaseTopic
from transcript_macro_analysis.extractors.section_extractor import SectionLevelExtractor

from ..conftest import FakeLLMClient, make_section, make_speaker, make_transcript


class _Mention(BaseMention):
    flag: str | None = None


class _Topic(BaseTopic):
    name = "topic_x"
    description = "extractor test topic"
    mention_schema = _Mention

    def __init__(self, *, relevant: bool = True) -> None:
        self._relevant = relevant
        self.prompt_calls: list[str] = []

    def is_relevant(self, section_text: str) -> bool:
        return self._relevant

    def build_extraction_prompt(
        self, section_text: str, context: dict[str, Any]
    ) -> str:
        prompt = f"PROMPT::{context.get('section_name')}::{section_text}"
        self.prompt_calls.append(prompt)
        return prompt


def _wrap(topic: _Topic, *mentions: _Mention) -> Any:
    """Build the dynamically-generated MentionList instance for a topic."""
    return topic.mention_list_schema(mentions=list(mentions))


def test_extract_stamps_event_id_and_section_metadata(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    """Identifier fields must come from the extractor, not from the LLM output."""
    topic = _Topic()
    # The fake LLM intentionally returns mentions with WRONG identifiers;
    # the extractor must overwrite them.
    llm = FakeLLMClient(
        responses=[
            _wrap(
                topic,
                _Mention(
                    event_id="wrong",
                    section_type="wrong",
                    section_name="wrong",
                    speaker_id="spk_001",
                    quote="from presentation",
                    flag="a",
                ),
            ),
            _wrap(
                topic,
                _Mention(
                    event_id="wrong",
                    section_type=None,
                    section_name=None,
                    speaker_id="spk_001",
                    quote="from q-and-a",
                    flag="b",
                ),
            ),
        ]
    )
    store = MagicMock()
    extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

    mentions = extractor.extract(transcript, headline)

    assert len(mentions) == 2
    assert all(m.event_id == "12345" for m in mentions)
    assert {m.section_name for m in mentions} == {"presentation", "q-and-a"}
    assert {m.section_type for m in mentions} == {"report"}
    assert len(llm.calls) == 2


def test_extract_skips_section_when_topic_filters_out(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    topic = _Topic(relevant=False)
    llm = FakeLLMClient(responses=[])
    store = MagicMock()
    extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

    out = extractor.extract(transcript, headline)
    assert out == []
    assert llm.calls == []


def test_extract_returns_empty_when_llm_returns_no_mentions(
    transcript: EventTranscript, headline: EventHeadlineModel
) -> None:
    topic = _Topic()
    llm = FakeLLMClient(responses=[_wrap(topic), _wrap(topic)])
    store = MagicMock()
    extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

    assert extractor.extract(transcript, headline) == []
    assert len(llm.calls) == 2  # one call per non-empty section


def test_extract_skips_sections_with_no_text(headline: EventHeadlineModel) -> None:
    """Empty sections must not consume LLM calls."""
    transcript = make_transcript(
        speakers={"spk_001": make_speaker("spk_001")},
        sections=[
            make_section(turns=[]),
            make_section(turns=[("spk_001", [""])]),  # only-empty utterances
        ],
    )
    topic = _Topic()
    llm = FakeLLMClient(responses=[])
    store = MagicMock()
    extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

    assert extractor.extract(transcript, headline) == []
    assert llm.calls == []
