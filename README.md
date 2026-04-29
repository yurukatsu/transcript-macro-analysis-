# transcript-macro-analysis

[日本語版 README はこちら](README.ja.md).

LLM-driven macro analysis of earnings-call transcripts. Each analytical theme
(e.g. cost pass-through to consumers, datacenter capex, AI-driven layoffs,
private-credit deterioration) is implemented as a topic class that produces
structured, citation-grounded mentions across a corpus of transcripts.

## Architecture

A two-stage pipeline built on abstract base classes so each layer can be swapped:

```
DataSource  →  Extractor  ──per Section, per topic──>  Mentions (Pydantic)
                  │                                       │
                  └─ LLM ──structured_output──┐           │
                                              ▼           ▼
                                         Topic prompt    Store (JSONL)
                                                          │
                                                          ▼
                                                       Aggregator → Aggregation
```

- **Stage 1 — Extraction.** For each `(transcript, headline)` pair, the
  extractor walks the sections, builds a topic-specific prompt, and asks the
  LLM to return a list of typed `Mention` objects (with grounded citations).
- **Stage 2 — Aggregation.** Cross-transcript reasoning over the stored
  mentions: time-series, sector cuts, sentiment distributions, lag analysis.

Every layer has a `Base*` ABC in [`core/`](src/transcript_macro_analysis/core),
with concrete implementations in sibling packages.

## Setup

```bash
uv sync
```

`pyproject.toml` declares a hatchling backend that installs the package from
[`src/transcript_macro_analysis`](src/transcript_macro_analysis), so a plain
`uv run python -c "import transcript_macro_analysis"` works after sync.

## Quick start

[`scripts/run_extractor.py`](scripts/run_extractor.py) is the generic
runner — it picks a topic from the registry in
[`scripts/_lib.py`](scripts/_lib.py) and extracts one event:

```python
from pathlib import Path

from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.extractors.section_extractor import (
    SectionLevelExtractor,
)
from transcript_macro_analysis.llm.ollama import OllamaClient
from transcript_macro_analysis.stores.jsonl_store import JsonlStore
from transcript_macro_analysis.topics.pricing_power import (
    PricingPowerMention,
    PricingPowerTopic,
)

source = JsonFileDataSource(Path("data/raw"))
transcript, headline = source.load("16583227")  # FedEx

topic = PricingPowerTopic()
llm = OllamaClient(model="qwen3.5:0.8b", num_ctx=16384)
store = JsonlStore(
    "data/extractions",
    registry={topic.name: PricingPowerMention},
)
extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

extractor.run([(transcript, headline)])
mentions = store.query(topic.name, event_id="16583227")
```

Or just run via the CLI:

```bash
uv run python scripts/run_extractor.py --topic pricing_power
uv run python scripts/run_extractor.py --topic datacenter_capex --scope transcript
```

Available topics live in
[`scripts/_lib.py`](scripts/_lib.py)'s `TOPIC_REGISTRY`; adding a new
one is a one-line edit there once the topic class exists.

### Section-level vs. transcript-level extraction

Two concrete extractors are available:

- `SectionLevelExtractor` — one LLM call per Section (Prepared Remarks,
  Q&A, ...). Better localisation; section attribution is stamped from
  the extractor side. Default and used by the script above.
- `TranscriptLevelExtractor` — one LLM call covering the entire
  transcript with `=== Section: ... ===` markers in the body. Useful
  when cross-section reasoning matters (e.g. a Q&A reply that picks up
  on prepared remarks). Section attribution is recovered post-hoc by
  verbatim quote lookup.

Inspect what either would send without spending API calls:

```bash
uv run python scripts/inspect_prompts.py --scope section     # default
uv run python scripts/inspect_prompts.py --scope transcript
```

## Layout

```
src/transcript_macro_analysis/
├── core/                    # Abstract base classes (the contract)
│   ├── llm.py               # BaseLLMClient
│   ├── data_source.py       # BaseDataSource
│   ├── store.py             # BaseStore
│   ├── extractor.py         # BaseExtractor
│   ├── aggregator.py        # BaseAggregator
│   ├── topic.py             # BaseTopic
│   ├── sentiment.py         # Sentiment / SentimentMention / BaseSentimentTopic
│   ├── schema.py            # BaseMention / BaseAggregation
│   ├── metadata.py          # BaseMetadataResolver
│   └── types.py             # TranscriptModel / HeadlineModel (lsegkd aliases)
├── llm/                     # Concrete LLM clients
│   ├── openai.py            # OpenAIClient (production default)
│   ├── anthropic.py         # AnthropicClient (Claude Opus / Sonnet / Haiku)
│   └── ollama.py            # OllamaClient (local, used in tests)
├── data_sources/            # Concrete sources
│   └── json_file.py         # JsonFileDataSource
├── stores/                  # Concrete stores
│   └── jsonl_store.py       # JsonlStore
├── extractors/              # Concrete extractors
│   ├── section_extractor.py    # SectionLevelExtractor   (1 call per Section)
│   ├── transcript_extractor.py # TranscriptLevelExtractor (1 call per transcript)
│   └── _render.py              # Shared dialogue / roster rendering helpers
├── aggregators/             # Concrete Stage-2 aggregators
│   └── event_sentiment.py   # EventSentimentAggregator (per-event row)
├── metadata/                # Concrete event-metadata resolvers
│   └── parquet_cache.py     # ParquetEventMetadataResolver
└── topics/                  # Concrete analytical themes
    ├── pricing_power.py            # PricingPowerTopic
    ├── cost_hedging_margin.py      # CostHedgingMarginTopic
    ├── oil_geopolitical_risk.py    # OilGeopoliticalRiskTopic
    ├── datacenter_capex.py         # DatacenterCapexTopic
    ├── ai_workforce_displacement.py # AIWorkforceDisplacementTopic
    └── private_credit_deterioration.py # PrivateCreditDeteriorationTopic
```

## Event metadata layer

For aggregation, mentions need to be joined with company / sector / ticker
metadata. The resolver layer is split:

- **Bootstrap (one-off)**: [`scripts/build_event_metadata.py`](scripts/build_event_metadata.py)
  reads every headline plus `data/raw/security_code_list.csv`, joins on
  the primary RIC, and writes
  `data/processed/event_metadata.parquet`.
- **Runtime (long-lived)**: `ParquetEventMetadataResolver` reads that
  parquet via the `BaseEventMetadataResolver` ABC.

Future sources (API, DB) plug in at the build-script level so `src/`
never needs to know how the metadata was obtained.

```python
from transcript_macro_analysis import ParquetEventMetadataResolver

resolver = ParquetEventMetadataResolver("data/processed/event_metadata.parquet")
df = resolver.to_dataframe()  # join key for mentions
resolver.resolve("16583227")  # one event's metadata as dict
```

## Extending

| To add a new...        | Implement                                | Place under         |
| ---------------------- | ---------------------------------------- | ------------------- |
| Analytical topic       | `BaseSentimentTopic` (or `BaseTopic`)    | `topics/`           |
| LLM provider           | `BaseLLMClient`                          | `llm/`              |
| Data source            | `BaseDataSource`                         | `data_sources/`     |
| Storage backend        | `BaseStore`                              | `stores/`           |
| Extraction granularity | `BaseExtractor` (e.g. turn-level, RAG)   | `extractors/`       |
| Event metadata source  | `BaseEventMetadataResolver`              | `metadata/`         |
| Aggregation            | `BaseAggregator`                         | `aggregators/`      |

A `BaseSentimentTopic` subclass needs three things:

1. `name` and `description` class attributes.
2. A `mention_schema` that subclasses `SentimentMention` and adds
   topic-specific fields with `Field(description=...)`.
3. A `score_rubric()` that defines the meaning of each score in `[-2, +2]` —
   the rubric is injected into the prompt verbatim, so unanchored scores are
   prevented at the source.

See [docs/adding_topics.md](docs/adding_topics.md) for the step-by-step recipe,
rubric design guidance, and common pitfalls.

## Testing

```bash
uv run pytest
```

The suite uses a `FakeLLMClient` and minimal `transcript`/`headline` fixture
builders in [`tests/conftest.py`](tests/conftest.py), so no model calls or
real data files are needed.

## Documentation

- [docs/adding_topics.md](docs/adding_topics.md) — how to add a new sentiment
  analysis topic (English).
- [docs/adding_topics.ja.md](docs/adding_topics.ja.md) — same, in Japanese.

## Development

```bash
uv run isort .
uv run ruff check --fix .
uv run ruff format .
```

All public functions and methods carry Google-style docstrings (`Args:` /
`Returns:` / `Raises:` where relevant); please keep new code consistent.
