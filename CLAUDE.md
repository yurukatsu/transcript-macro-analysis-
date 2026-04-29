# CLAUDE.md

Project-specific guidance for Claude. Read this before making non-trivial
changes to the codebase.

## What this project is

LLM-driven macro analysis of LSEG earnings-call transcripts. Concrete
analytical themes (pricing power, cost-hedging-margin pressure, oil /
geopolitical risk, datacenter capex, AI layoffs, private-credit
deterioration) are implemented as topic classes that produce typed,
citation-grounded mentions over a corpus of ~700 transcripts in
[`data/raw/`](data/raw).

## Architecture conventions

The codebase is intentionally **abstract-first**: every layer has a `Base*` ABC
in [`src/transcript_macro_analysis/core/`](src/transcript_macro_analysis/core)
and one or more concrete implementations in sibling packages
([`llm/`](src/transcript_macro_analysis/llm),
[`stores/`](src/transcript_macro_analysis/stores),
[`data_sources/`](src/transcript_macro_analysis/data_sources),
[`extractors/`](src/transcript_macro_analysis/extractors),
[`topics/`](src/transcript_macro_analysis/topics)).

When adding a new capability, **prefer extending an existing ABC over a
one-off helper**. If something genuinely doesn't fit, propose a new ABC in
`core/` rather than mixing concerns into a concrete class.

| Concept              | ABC in `core/`         | Concrete examples                  |
| -------------------- | ---------------------- | ---------------------------------- |
| LLM provider         | `BaseLLMClient`        | `OpenAIClient`, `AnthropicClient`, `OllamaClient` |
| Data source          | `BaseDataSource`       | `JsonFileDataSource`               |
| Storage              | `BaseStore`            | `JsonlStore`                       |
| Stage-1 extractor    | `BaseExtractor`        | `SectionLevelExtractor`, `TranscriptLevelExtractor` |
| Stage-2 aggregator   | `BaseAggregator`       | `EventSentimentAggregator`         |
| Event metadata       | `BaseEventMetadataResolver` | `ParquetEventMetadataResolver` |
| Analytical topic     | `BaseTopic` / `BaseSentimentTopic` | `PricingPowerTopic`      |
| Output mention       | `BaseMention` / `SentimentMention` | per-topic subclass       |

### Two-stage pipeline

1. **Extraction (per transcript).** Two granularities are available:
   - `SectionLevelExtractor` — one LLM call per Section. Section
     attribution is stamped directly from the iterating extractor.
   - `TranscriptLevelExtractor` — one LLM call covering the whole
     transcript (with `=== Section: ... ===` body markers). Section
     attribution is recovered post-hoc by verbatim quote lookup.

   In both cases identifier fields (`event_id`, `section_type`,
   `section_name`) are stamped by the extractor *after* the LLM call —
   do not ask the model to echo metadata.
2. **Aggregation (cross-transcript).** Loaded from the store, joined with
   metadata (sector, country, date), and summarised per theme.

### Sentiment scoring

`Sentiment` is a generic Pydantic model with `score (-2..+2)`, `reason`,
`citations`, `confidence (1..4)`. The numeric scale is meaningless without
the per-topic **rubric**, so `BaseSentimentTopic.score_rubric()` is abstract:
every concrete topic must define what each integer means for itself.
The rubric is injected verbatim into the prompt by
`BaseSentimentTopic.build_extraction_prompt`.

## Domain types

`TranscriptModel` and `HeadlineModel` in
[`core/types.py`](src/transcript_macro_analysis/core/types.py) are aliases for
`lsegkd.xml.transcript.EventTranscript` and
`lsegkd.api.services.street_events.methods._get_event_headlines.EventHeadlineModel`.
Don't redefine them; import from `core.types` instead.

The transcript hierarchy is `Transcript → Episode → Section[] → Turn[] → Segment[]`.
Section types include `presentation` and `q-and-a`.

## Code style

- **Docstrings.** Every public function and method has a Google-style docstring
  with `Args:` / `Returns:` (and `Raises:` where it applies). Keep this
  convention for new code; do not skip args/returns.
- **Comments.** Only when the *why* is non-obvious. Type hints and named
  fields document the *what*.
- **Pydantic.** Use `Field(description=...)` for every mention field; the
  description flows into the LLM's JSON schema and improves extraction quality.
- **Optional metadata.** Mention identifier fields default to `None` because
  the extractor stamps them after the LLM call.

## Common commands

```bash
uv sync                               # install/refresh deps
uv run python scripts/run_extractor.py --topic pricing_power  # extract
uv run python scripts/inspect_prompts.py        # see what gets sent to LLM
uv run python scripts/inspect_prompts.py --scope transcript
uv run isort .                        # sort imports
uv run ruff check --fix .             # lint with auto-fix
uv run ruff format .                  # format
uv run pytest                         # run the test suite
```

The package uses a hatchling backend (`pyproject.toml`), so editable installs
work out of the box; `PYTHONPATH=src` is **not** needed.

## Testing conventions

- Every layer has tests under [`tests/`](tests) mirroring the source layout.
- Shared fixtures live in [`tests/conftest.py`](tests/conftest.py):
  - `FakeLLMClient` — a `BaseLLMClient` that returns pre-canned responses
    in order. Use it for any test that invokes an extractor.
  - `make_transcript` / `make_headline` / `make_section` / `make_speaker` —
    minimal builders for `lsegkd` Pydantic models. Prefer these over
    loading real JSONs from `data/raw/`.
- File I/O tests must use `tmp_path` (pytest fixture) — never write
  inside `data/`.
- A test that invokes the LLM through `OpenAIClient`/`OllamaClient`
  directly should be skipped by default; if you add one, gate it with a
  marker so `uv run pytest` stays offline-clean.

## Running locally vs. in tests

- **Default LLM:** `OpenAIClient` (gpt-4o-mini) for production extractions.
- **Tests / local exploration:** `OllamaClient` against a local Ollama server.
  Long sections require raising `num_ctx` (Ollama's default 2048 tokens is
  far too small for full earnings-call sections); `num_ctx=16384` is a
  reasonable starting point for 9b-class models.

## Experiments live under `scripts/`

Each ad-hoc / parameterised run is one self-contained file in
[`scripts/`](scripts):

- [`scripts/run_extractor.py`](scripts/run_extractor.py) — generic
  Stage-1 runner; ``--topic <name>`` picks from the registry.
- [`scripts/inspect_prompts.py`](scripts/inspect_prompts.py) — render
  prompts without spending API calls.
- [`scripts/build_event_metadata.py`](scripts/build_event_metadata.py)
  — bootstrap the event-metadata parquet from raw inputs.
- [`scripts/_lib.py`](scripts/_lib.py) — shared registry
  (`TopicName`, `TOPIC_REGISTRY`, `Scope`, `EXTRACTOR_BY_SCOPE`); both
  `run_extractor.py` and `inspect_prompts.py` import from it. Adding a
  new topic to the CLI is a one-line entry here once the topic class
  exists in `src/transcript_macro_analysis/topics/`.

Don't reintroduce a top-level `main.py` — the `scripts/` convention is
intentional so multiple experiments can coexist. When new boilerplate
accumulates, extract it into `_lib.py` rather than back into `src/`.

## Event metadata layer

The metadata source is intentionally external to `src/`:

- **Bootstrap script** ([`scripts/build_event_metadata.py`](scripts/build_event_metadata.py))
  reads raw inputs and writes `data/processed/event_metadata.parquet`.
- **Runtime resolver** (`ParquetEventMetadataResolver`) only knows how
  to read that parquet. When the upstream source changes (CSV today,
  API/DB tomorrow), modify the build script — `src/` stays the same.
- Aggregators must depend on `BaseEventMetadataResolver`, never on the
  parquet path or CSV directly.

## Logging convention

We split stdout (data output) from logger (status / progress / errors)
so batch runs and inspectors don't fight each other:

- **`print`**: the script's primary *data output* — extracted mentions,
  rendered prompts, parquet stats. Goes to stdout, easy to redirect.
- **`from loguru import logger`**: status messages, per-event progress,
  failures. Goes to stderr by default.
- `BaseExtractor.run()` already wraps each event in `try/except`,
  logging failures with full traceback via `logger.exception(...)` and
  continuing to the next event. Failed events are **not** marked
  processed in the store, so a re-run will retry them.
- Scripts log a single `logger.info("starting topic={} event_id={} ...")`
  banner; per-event `extracted` / `skip cached` / `extract failed` lines
  come from `BaseExtractor.run()` itself.
- For long batch runs, scripts can add a file sink before invoking the
  extractor:

  ```python
  logger.add("data/logs/{time:YYYY-MM-DD}-{topic}.log", rotation="50 MB")
  ```

  Don't bake file sinks into `src/` — the library leaves all sink
  configuration to the caller.

## Storage layout

`JsonlStore` writes one JSONL per `(topic, event_id)` pair at
`{root}/{topic}/{event_id}.jsonl`. File presence answers cache lookups —
no sidecar index. Zero-mention events are recorded as empty files.

## Adding a new analytical topic

[`docs/adding_topics.md`](docs/adding_topics.md) is the authoritative recipe
(rubric design, schema conventions, common pitfalls, testing template). When
the user asks to add a topic, follow that document — do not reinvent the
structure from scratch.

## Things to avoid

- Putting concrete classes in `core/`. Concrete = sibling package.
- Asking the LLM to echo metadata it cannot reliably know (event_id, etc.).
  Stamp such fields post-hoc in the extractor.
- Free-text sentiment scores. Always define a rubric per topic.
- `from .type` (the old `type.py` is gone — use `from .types`).
- `DataLoader` (renamed to `JsonFileDataSource` and moved to
  `data_sources/`).
