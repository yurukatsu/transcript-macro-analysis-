from typing import Any

from ..core.extractor import BaseExtractor
from ..core.schema import BaseMention
from ..core.topic import BaseTopic
from ..core.types import HeadlineModel, TranscriptModel
from ._render import build_event_context, render_full_roster, render_section


class TranscriptLevelExtractor(BaseExtractor[BaseMention]):
    """One structured-output LLM call per **transcript** (all sections at once).

    The whole event is rendered as a single body with explicit
    ``=== Section: type / name ===`` headers so the model can still see
    the structure. Section attribution for each emitted mention is
    recovered post-hoc by looking up which original section's rendered
    text contains the mention's verbatim ``quote``; the LLM is never
    asked to echo metadata it cannot know reliably.

    Use this when:
    - Cross-section reasoning matters (Q&A referencing prepared remarks).
    - The full transcript fits comfortably within the model's context.
    - LLM cost / latency per transcript needs to be one call, not N.
    """

    def extract(
        self, transcript: TranscriptModel, headline: HeadlineModel
    ) -> list[BaseMention]:
        """Send one prompt covering the entire transcript and stamp mentions.

        Args:
            transcript: The full event transcript.
            headline: The matching event headline.

        Returns:
            All mentions found across the whole call. Section attribution
            is filled by post-hoc verbatim-quote lookup; falls back to
            ``None`` when the quote cannot be located in any section
            (which should not happen if the LLM honoured the verbatim
            rule).
        """
        event_id = str(headline.EventId)
        prompt = self.build_prompt(self.topic, transcript, headline)
        result = self.llm.structured_call(prompt, self.topic.mention_list_schema)

        section_texts = [
            (section, render_section(section))
            for section in transcript.transcript.episode.sections
        ]

        out: list[BaseMention] = []
        for mention in getattr(result, "mentions", []):
            mention.event_id = event_id
            section = self._attribute_quote(mention.quote, section_texts)
            mention.section_type = section.type if section is not None else None
            mention.section_name = section.name if section is not None else None
            out.append(mention)
        return out

    @classmethod
    def build_prompt(
        cls,
        topic: BaseTopic,
        transcript: TranscriptModel,
        headline: HeadlineModel,
    ) -> str:
        """Build the single prompt covering the whole transcript.

        Useful for inspection without invoking the LLM.

        Args:
            topic: Topic whose prompt builder is used.
            transcript: The full event transcript.
            headline: The matching event headline.

        Returns:
            The complete prompt string. ``None`` is returned only if the
            transcript renders to empty (no non-empty sections), but in
            practice :meth:`extract` always produces a prompt.
        """
        body = cls._render_full_body(transcript)
        ctx = {
            **build_event_context(headline),
            "section_type": None,
            "section_name": "full transcript (all sections)",
            "speakers_roster": render_full_roster(transcript.transcript.speakers),
        }
        return topic.build_extraction_prompt(body, ctx)

    @staticmethod
    def _render_full_body(transcript: TranscriptModel) -> str:
        """Render every section with a ``=== Section: ... ===`` marker.

        Args:
            transcript: The full event transcript.

        Returns:
            Concatenated section bodies separated by blank lines.
            Sections that render to empty text are skipped.
        """
        chunks: list[str] = []
        for section in transcript.transcript.episode.sections:
            text = render_section(section)
            if not text.strip():
                continue
            label = (
                " / ".join(p for p in (section.type, section.name) if p) or "(unnamed)"
            )
            chunks.append(f"=== Section: {label} ===\n{text}")
        return "\n\n".join(chunks)

    @staticmethod
    def _attribute_quote(
        quote: str, section_texts: list[tuple[Any, str]]
    ) -> Any | None:
        """Locate the section whose rendered text contains ``quote``.

        Args:
            quote: The mention's verbatim quote string.
            section_texts: List of ``(section, rendered_text)`` pairs in
                transcript order.

        Returns:
            The first matching ``Section`` object, or ``None`` if no
            section contains the quote as a substring.
        """
        for section, text in section_texts:
            if quote and quote in text:
                return section
        return None
