from pydantic import BaseModel


class BaseMention(BaseModel):
    """A topic-relevant statement extracted from one section of a transcript.

    Subclasses add topic-specific fields (sentiment, magnitude, lag estimate, ...).
    Identifier fields default to ``None`` because the extractor stamps them
    after the LLM call rather than asking the model to echo metadata.
    """

    event_id: str | None = None
    section_type: str | None = None
    section_name: str | None = None
    speaker_id: str
    quote: str


class BaseAggregation(BaseModel):
    """Cross-transcript aggregation result for a topic."""
