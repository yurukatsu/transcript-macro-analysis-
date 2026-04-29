from typing import Any, Iterator

from ..core.extractor import BaseExtractor
from ..core.schema import BaseMention
from ..core.topic import BaseTopic
from ..core.types import HeadlineModel, TranscriptModel
from ._render import build_event_context, render_roster, render_section


class SectionLevelExtractor(BaseExtractor[BaseMention]):
    """One structured-output LLM call per :class:`Section`.

    Each section's turns are flattened into ``[speaker_id] text`` lines so
    the model can attribute quotes back to a known speaker id. Event- and
    section-level identifiers are stamped onto returned mentions after
    the LLM call rather than relied on from the model.
    """

    def extract(
        self, transcript: TranscriptModel, headline: HeadlineModel
    ) -> list[BaseMention]:
        """Extract mentions for every section of one transcript.

        Skips sections that render to empty text or that the topic
        rejects via :meth:`~BaseTopic.is_relevant`.

        Args:
            transcript: The full event transcript.
            headline: The matching event headline.

        Returns:
            All mentions found across all sections, in section order.
            May be empty.
        """
        event_id = str(headline.EventId)
        out: list[BaseMention] = []
        for section, prompt in self.iter_section_prompts(
            self.topic, transcript, headline
        ):
            result = self.llm.structured_call(prompt, self.topic.mention_list_schema)
            for mention in getattr(result, "mentions", []):
                # Identifier fields are metadata the LLM cannot know
                # reliably; always stamp from the extractor's context.
                mention.event_id = event_id
                mention.section_type = section.type
                mention.section_name = section.name
                out.append(mention)
        return out

    @classmethod
    def iter_section_prompts(
        cls,
        topic: BaseTopic,
        transcript: TranscriptModel,
        headline: HeadlineModel,
    ) -> Iterator[tuple[Any, str]]:
        """Yield ``(section, prompt)`` pairs for inspection without LLM calls.

        Applies the same skip rules as :meth:`extract` (empty sections and
        sections rejected by :meth:`BaseTopic.is_relevant`), so the prompts
        you see here are exactly what would be sent to the LLM.

        Args:
            topic: Topic whose prompt builder is used.
            transcript: The full event transcript.
            headline: The matching event headline.

        Yields:
            Tuples of ``(section, prompt_string)`` in transcript order.
        """
        speakers = transcript.transcript.speakers
        base_ctx = build_event_context(headline)
        for section in transcript.transcript.episode.sections:
            section_text = render_section(section)
            if not section_text.strip():
                continue
            if not topic.is_relevant(section_text):
                continue
            ctx = {
                **base_ctx,
                "section_type": section.type,
                "section_name": section.name,
                "speakers_roster": render_roster(section, speakers),
            }
            yield section, topic.build_extraction_prompt(section_text, ctx)
