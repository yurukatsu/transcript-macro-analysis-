from abc import ABC, abstractmethod
from functools import cached_property
from typing import Any

from pydantic import BaseModel, create_model

from .schema import BaseMention


class BaseTopic(ABC):
    """A single analytical theme (e.g. cost pass-through, datacenter capex).

    Concrete topics declare:
    - ``name`` / ``description``: identifiers used for storage and prompts.
    - ``mention_schema``: a :class:`BaseMention` subclass with topic-specific fields.
    - ``build_extraction_prompt``: how to ask an LLM to find mentions in a section.
    """

    name: str
    description: str
    mention_schema: type[BaseMention]

    @abstractmethod
    def build_extraction_prompt(
        self, section_text: str, context: dict[str, Any]
    ) -> str:
        """Build the prompt used by an extractor for one section.

        Args:
            section_text: Rendered section dialogue (one ``[speaker_id] text``
                line per turn).
            context: Event- and section-level metadata supplied by the
                extractor (company name, date, section type, speaker roster).

        Returns:
            The full prompt string to pass to the LLM.
        """

    def is_relevant(self, section_text: str) -> bool:
        """Optional fast pre-filter to skip clearly off-topic sections.

        Args:
            section_text: Rendered section dialogue.

        Returns:
            True if the section should be sent to the LLM. The default
            implementation always returns True.
        """
        return True

    @cached_property
    def mention_list_schema(self) -> type[BaseModel]:
        """Wrapper schema with a single ``mentions: list[mention_schema]`` field.

        Used so that :func:`with_structured_output` can return a list of
        mentions in a single call.

        Returns:
            A dynamically-built Pydantic model class wrapping
            ``mention_schema``.
        """
        return create_model(
            f"{self.mention_schema.__name__}List",
            mentions=(list[self.mention_schema], ...),
        )
