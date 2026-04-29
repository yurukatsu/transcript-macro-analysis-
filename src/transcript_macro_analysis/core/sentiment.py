from abc import abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from .schema import BaseMention
from .topic import BaseTopic


class Sentiment(BaseModel):
    """Topic-anchored sentiment with grounded citations.

    The numeric ``score`` is meaningless without the rubric supplied by the
    enclosing :class:`BaseSentimentTopic`; the rubric is injected into both
    the prompt and the JSON schema description so the LLM has consistent
    anchors.
    """

    score: int = Field(
        ...,
        ge=-2,
        le=2,
        description=(
            "Topic-anchored sentiment score in [-2, +2]. The exact meaning of "
            "each score is defined by the topic's rubric in the prompt; the "
            "LLM must use those anchors verbatim, not a generic positive/negative axis."
        ),
    )
    reason: str = Field(
        ...,
        description="One-sentence justification grounded in the section text.",
    )
    citations: list[str] = Field(
        default_factory=list,
        description=(
            "Verbatim quote fragments from the section that support the score. "
            "Must be exact substrings of the section text — do not paraphrase."
        ),
    )
    confidence: int = Field(
        ...,
        ge=1,
        le=4,
        description=(
            "Confidence in the score on a 1-4 scale defined by the topic's "
            "confidence rubric. Use the rubric anchors verbatim."
        ),
    )


class SentimentMention(BaseMention):
    """A mention that carries a topic-anchored Sentiment."""

    sentiment: Sentiment


class BaseSentimentTopic(BaseTopic):
    """Topic that emits :class:`SentimentMention` subclasses with a rubric.

    Subclasses MUST:
    - declare ``mention_schema`` as a :class:`SentimentMention` subclass;
    - implement :meth:`score_rubric` returning anchors for every score in [-2, +2].

    Subclasses MAY:
    - override :meth:`confidence_rubric` if the default is unsuitable;
    - override :meth:`build_extraction_prompt` for fully custom prompts.
    """

    mention_schema: type[SentimentMention]

    @abstractmethod
    def score_rubric(self) -> dict[int, str]:
        """Return rubric anchors keyed by score.

        All five integer scores in ``[-2, -1, 0, 1, 2]`` MUST be present.

        Returns:
            Mapping from score (-2..+2) to a one-sentence anchor describing
            what that score means for this topic.
        """

    def confidence_rubric(self) -> dict[int, str]:
        """Return the confidence rubric used in the prompt.

        Returns:
            Mapping from confidence level (1..4) to its anchor description.
            The default scale runs from "speculative/hedged" (1) to
            "explicit with concrete details" (4).
        """
        return {
            1: "Tangentially related; speculative or heavily hedged.",
            2: "Implied but not explicit; reading between the lines.",
            3: "Stated clearly but with limited specifics.",
            4: "Stated explicitly with concrete details (numbers, timing, named programs).",
        }

    def build_extraction_prompt(
        self, section_text: str, context: dict[str, Any]
    ) -> str:
        """Build a prompt that injects the score and confidence rubrics.

        Args:
            section_text: Rendered section dialogue (one
                ``[speaker_id] text`` line per turn).
            context: Event- and section-level metadata. Recognised keys are
                ``company_name``, ``start_datetime``, ``section_type``,
                ``section_name``, and ``speakers_roster``.

        Returns:
            A prompt string instructing the LLM to extract topic-relevant
            mentions and score them using the topic's rubric.
        """
        score_lines = "\n".join(
            f"  {k:+d}: {v}" for k, v in sorted(self.score_rubric().items())
        )
        confidence_lines = "\n".join(
            f"  {k}: {v}" for k, v in sorted(self.confidence_rubric().items())
        )
        company = context.get("company_name") or "(unknown)"
        date = context.get("start_datetime") or "(unknown)"
        section_label = (
            " / ".join(
                p
                for p in (context.get("section_type"), context.get("section_name"))
                if p
            )
            or "(unspecified)"
        )
        roster = context.get("speakers_roster") or "  (no roster available)"

        return (
            "You are extracting topic-relevant statements from an earnings-call section.\n\n"
            f"Topic: {self.name}\n"
            f"Description: {self.description}\n\n"
            "Score rubric — use these anchors verbatim, do not invent intermediate meanings:\n"
            f"{score_lines}\n\n"
            "Confidence rubric:\n"
            f"{confidence_lines}\n\n"
            "Rules:\n"
            "- Only emit a mention if the statement is directly relevant to the topic.\n"
            "- speaker_id MUST be one of the bracketed [spk_xxx] ids appearing in the section text.\n"
            "- quote MUST be a verbatim contiguous substring of the section text.\n"
            "- sentiment.citations MUST each be verbatim substrings of the section text.\n"
            "- If no relevant statements appear, return an empty list. Do not fabricate.\n\n"
            f"Company: {company}\n"
            f"Date: {date}\n"
            f"Section: {section_label}\n\n"
            "Speakers in this section:\n"
            f"{roster}\n\n"
            "Section text:\n"
            '"""\n'
            f"{section_text}\n"
            '"""\n'
        )
