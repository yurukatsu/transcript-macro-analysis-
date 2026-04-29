"""Print the prompts that would be sent to the LLM for one event.

Useful for tuning a topic's prompt or rubric without spending API calls.
Switch ``--scope`` between ``section`` (one prompt per Section, what
:class:`SectionLevelExtractor` would send) and ``transcript`` (a single
prompt covering the whole event, what :class:`TranscriptLevelExtractor`
would send). Topics are registered in :mod:`scripts._lib`.
"""

from pathlib import Path

import typer
from _lib import TOPIC_REGISTRY, Scope, TopicName

from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.extractors.section_extractor import SectionLevelExtractor
from transcript_macro_analysis.extractors.transcript_extractor import (
    TranscriptLevelExtractor,
)

DATA_DIR = Path("data/raw")
DEFAULT_EVENT_ID = "16608266"


def main(
    event_id: str = typer.Option(
        DEFAULT_EVENT_ID,
        "--event-id",
        help="Event id to load from data/raw/.",
    ),
    topic: TopicName = typer.Option(
        TopicName.pricing_power,
        "--topic",
        help="Which registered topic's prompt to render.",
    ),
    scope: Scope = typer.Option(
        Scope.section,
        "--scope",
        help=(
            "section: one prompt per Section. "
            "transcript: one prompt covering the whole event."
        ),
    ),
) -> None:
    """Render prompts for one event in either ``section`` or ``transcript`` scope.

    Args:
        event_id: Identifier of the event whose prompts to render.
        topic: Which registered topic's prompt builder to use.
        scope: Section-level or transcript-level rendering.

    Returns:
        None. In ``section`` scope, prints each section's prompt with a
        header. In ``transcript`` scope, prints the single combined
        prompt. Always prints a ``# total prompts ...`` summary line.
    """
    source = JsonFileDataSource(DATA_DIR)
    transcript_obj, headline = source.load(event_id)
    topic_cls, _ = TOPIC_REGISTRY[topic]
    topic_obj = topic_cls()

    print(
        f"# event_id={event_id} ({headline.Organization.Name}) "
        f"topic={topic_obj.name} scope={scope.value}\n"
    )

    if scope is Scope.section:
        n = 0
        for section, prompt in SectionLevelExtractor.iter_section_prompts(
            topic_obj, transcript_obj, headline
        ):
            n += 1
            header = (
                f"=== prompt #{n}: {section.type or '(no type)'} "
                f"/ {section.name or '(no name)'} ==="
            )
            print(header)
            print(prompt)
            print()
        print(f"# total prompts that would be sent to LLM: {n}")
    else:
        prompt = TranscriptLevelExtractor.build_prompt(
            topic_obj, transcript_obj, headline
        )
        print(prompt)
        print()
        print("# total prompts that would be sent to LLM: 1")


if __name__ == "__main__":
    typer.run(main)
