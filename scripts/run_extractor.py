"""Generic runner: extract any registered topic from one event.

Invoke with ``uv run python scripts/run_extractor.py --topic <topic>``.
Requires ``ANTHROPIC_API_KEY`` to be set in the environment. Use
``--scope`` to switch between Section-level (default; one LLM call per
Section) and Transcript-level (one call covering the whole event)
extraction.

Topics are registered in :mod:`scripts._lib`; adding a new topic to the
CLI is a one-line change there once the topic class exists.
"""

from pathlib import Path

import typer
from _lib import EXTRACTOR_BY_SCOPE, TOPIC_REGISTRY, Scope, TopicName
from loguru import logger

from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.llm.anthropic import AnthropicClient
from transcript_macro_analysis.stores.jsonl_store import JsonlStore

DATA_DIR = Path("data/raw")
OUT_DIR = Path("data/extractions")
DEFAULT_EVENT_ID = "16583227"  # FedEx Corp — energy/fuel-sensitive
DEFAULT_MODEL = "claude-haiku-4-5-20251001"


def main(
    topic: TopicName = typer.Option(
        TopicName.pricing_power,
        "--topic",
        help="Which registered topic to extract.",
    ),
    event_id: str = typer.Option(
        DEFAULT_EVENT_ID,
        "--event-id",
        help="Event id to extract from (must exist under data/raw/).",
    ),
    model: str = typer.Option(
        DEFAULT_MODEL,
        "--model",
        help="Anthropic model id, e.g. claude-haiku-4-5 / claude-sonnet-4-6.",
    ),
    scope: Scope = typer.Option(
        Scope.section,
        "--scope",
        help=(
            "section: one LLM call per Section (SectionLevelExtractor). "
            "transcript: one call covering the whole event "
            "(TranscriptLevelExtractor)."
        ),
    ),
) -> None:
    """Run the chosen topic's extractor on a single event end-to-end.

    Args:
        topic: Registered topic name; chooses the topic class and mention
            schema from :data:`TOPIC_REGISTRY`.
        event_id: Identifier of the event to load and process.
        model: Anthropic model id for the extraction call(s).
        scope: Section-level or transcript-level extraction granularity.

    Returns:
        None. Side effects: writes
        ``{OUT_DIR}/{topic}/{event_id}.jsonl`` and prints a summary to stdout.
    """
    source = JsonFileDataSource(DATA_DIR)
    transcript, headline = source.load(event_id)

    topic_cls, mention_cls = TOPIC_REGISTRY[topic]
    topic_obj = topic_cls()
    llm = AnthropicClient(model=model)
    store = JsonlStore(OUT_DIR, registry={topic_obj.name: mention_cls})
    extractor_cls = EXTRACTOR_BY_SCOPE[scope]
    extractor = extractor_cls(llm=llm, topic=topic_obj, store=store)

    logger.info(
        "starting topic={} event_id={} ({}) model={} scope={} extractor={}",
        topic_obj.name,
        event_id,
        headline.Organization.Name,
        model,
        scope.value,
        extractor_cls.__name__,
    )
    extractor.run([(transcript, headline)], skip_cached=False)

    mentions = store.query(topic_obj.name, event_id=event_id)
    print(f"\nExtracted {len(mentions)} mention(s):\n")
    for i, m in enumerate(mentions, 1):
        print(f"--- mention {i} ---")
        print(m.model_dump_json(indent=2))


if __name__ == "__main__":
    typer.run(main)
