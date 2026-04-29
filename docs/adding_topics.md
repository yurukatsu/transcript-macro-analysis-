# Adding a Sentiment Analysis Topic

This guide walks through adding a new analytical theme as a
`BaseSentimentTopic` subclass. The pipeline already covers Stage 1
(extraction) end-to-end; you only need to define **what to extract** and
**how to score it**.

[日本語版はこちら](adding_topics.ja.md).

## When to use which base class

| Use                  | When                                                                     |
| -------------------- | ------------------------------------------------------------------------ |
| `BaseSentimentTopic` | Default. Statements should be scored on a topic-anchored [-2, +2] scale. |
| `BaseTopic`          | Pure structured extraction without scoring (e.g. listing companies).     |

Most macro themes (cost pass-through, capex sentiment, AI labour outlook,
credit deterioration) want a sentiment score, so default to
`BaseSentimentTopic`.

## Recipe

### 1. Define the Mention schema

Subclass `SentimentMention` and add topic-specific fields. Always use
`Field(description=...)` — the description is forwarded to the LLM's JSON
schema and improves extraction quality.

```python
# src/transcript_macro_analysis/topics/datacenter_capex.py

from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

CapexDirection = Literal["expanding", "maintaining", "cutting", "unclear"]


class DatacenterCapexMention(SentimentMention):
    direction: CapexDirection | None = Field(
        default=None,
        description=(
            "Whether the company is expanding, maintaining, or cutting "
            "datacenter capex relative to prior plans."
        ),
    )
    bottleneck: str | None = Field(
        default=None,
        description=(
            "Named bottleneck cited (e.g. 'GPU supply', 'power', "
            "'permitting'). Null if no specific bottleneck is mentioned."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker provides numeric capex figures or growth "
            "rates."
        ),
    )
```

Tips:

- Inherit from `SentimentMention` to get the `sentiment: Sentiment` field
  for free.
- Prefer `Literal["..."]` over free-text strings for enumerable fields —
  the LLM will adhere to the closed set.
- Make fields `Optional` (default `None`) when the section may not contain
  that detail. Required fields force the LLM to invent.

### 2. Define the Topic class

```python
class DatacenterCapexTopic(BaseSentimentTopic):
    name = "datacenter_capex"
    description = (
        "Datacenter / AI infrastructure capex commentary: investment pace, "
        "demand signals, supply bottlenecks (GPUs, power, permits). "
        "Higher score = bullish on continued investment."
    )
    mention_schema = DatacenterCapexMention

    def score_rubric(self) -> dict[int, str]:
        return {
            -2: "Cutting capex sharply or pausing planned builds; demand softening.",
            -1: "Trimming or deferring projects; cautious tone on payback.",
             0: "Mixed: some projects proceed, others paused; neutral commentary.",
            +1: "On-plan or modestly raising; demand visibility solid.",
            +2: "Aggressive expansion above plan; capacity-constrained, "
                "demand exceeds supply.",
        }
```

### 3. (Optional) Customise pre-filtering

If the topic is rarely discussed, override `is_relevant` to skip sections
that obviously don't mention it. Keep the check **fast and
false-positive-friendly** — a false negative wastes a real opportunity, a
false positive only routes the section to the model anyway.

```python
KEYWORDS = ("data center", "datacenter", "GPU", "AI infrastructure", "capex")

class DatacenterCapexTopic(BaseSentimentTopic):
    ...

    def is_relevant(self, section_text: str) -> bool:
        lowered = section_text.lower()
        return any(k.lower() in lowered for k in KEYWORDS)
```

### 4. Register the topic

(a) Re-export from the topics package:

```python
# src/transcript_macro_analysis/topics/__init__.py

from .datacenter_capex import DatacenterCapexMention, DatacenterCapexTopic
from .pricing_power import PricingPowerMention, PricingPowerTopic

__all__ = [
    "DatacenterCapexMention",
    "DatacenterCapexTopic",
    "PricingPowerMention",
    "PricingPowerTopic",
]
```

(b) Add to the CLI registry in `scripts/_lib.py`:

```python
class TopicName(str, Enum):
    datacenter_capex = "datacenter_capex"
    pricing_power = "pricing_power"
    # add your topic name here

TOPIC_REGISTRY = {
    ...
    TopicName.your_topic: (YourTopic, YourMention),
}
```

This makes ``--topic your_topic`` available to both
`scripts/run_extractor.py` and `scripts/inspect_prompts.py`
automatically.

## Score rubric design

The rubric is the most important part of the topic. The LLM sees it
verbatim in the prompt, so vague anchors lead to noisy scores.

### Required properties

- **All five integers (-2, -1, 0, 1, 2) must have an anchor.** A missing
  key leaves the model unanchored for that score.
- **Direction must be consistent.** Pick what "high score" means once —
  bullish on the macro theme — and stick to it. Don't flip mid-rubric.
- **Anchors should be mutually exclusive.** A speaker's statement should
  fit *one* anchor cleanly; if two could apply equally, the rubric needs
  sharpening.
- **Anchors should be testable.** Wording like "concrete pricing actions
  taken" is testable (a quote can prove it). "A positive tone" is not.

### Strong vs. weak anchors

| Strong                                                                         | Weak                       |
| ------------------------------------------------------------------------------ | -------------------------- |
| "Aggressive, fast pass-through (immediate or pre-emptive pricing actions)"     | "Very positive on pricing" |
| "Cutting capex sharply or pausing planned builds; demand softening"            | "Bearish capex"            |
| "Stated explicitly with concrete details (numbers, timing, named programs)"    | "High confidence"          |

The strong column gives the LLM a behavioural signal to look for; the weak
column begs the question.

### Direction conventions in this repo

**Higher score = more aggressive / bullish on the topic itself**, not
"good for the company." Macro analysis aggregates across companies, and
per-company "good news" reverses sign by sector (high oil prices = good
for energy producers, bad for airlines). Topic-anchored direction keeps
cross-sector aggregation meaningful.

## Testing your topic

Mirror the pattern under `tests/topics/`:

```python
# tests/topics/test_datacenter_capex.py

from transcript_macro_analysis.core.sentiment import (
    BaseSentimentTopic,
    SentimentMention,
)
from transcript_macro_analysis.topics.datacenter_capex import (
    DatacenterCapexMention,
    DatacenterCapexTopic,
)


def test_topic_inherits_sentiment_machinery() -> None:
    assert issubclass(DatacenterCapexTopic, BaseSentimentTopic)
    assert issubclass(DatacenterCapexMention, SentimentMention)


def test_score_rubric_covers_all_five_anchors() -> None:
    rubric = DatacenterCapexTopic().score_rubric()
    assert set(rubric.keys()) == {-2, -1, 0, 1, 2}
    for v in rubric.values():
        assert isinstance(v, str) and v.strip()
```

For end-to-end behaviour with a mocked LLM, see
[`tests/extractors/test_section_extractor.py`](../tests/extractors/test_section_extractor.py)
and the `FakeLLMClient` in [`tests/conftest.py`](../tests/conftest.py).

## Running the extractor

Once the topic is registered in `scripts/_lib.py` (Step 4b above), the
generic CLI works without further changes:

```bash
uv run python scripts/run_extractor.py --topic your_topic
uv run python scripts/run_extractor.py --topic your_topic --scope transcript
```

To run on the full corpus from a Python script:

```python
from transcript_macro_analysis import JsonFileDataSource
from transcript_macro_analysis.extractors.section_extractor import (
    SectionLevelExtractor,
)
from transcript_macro_analysis.llm.openai import OpenAIClient
from transcript_macro_analysis.stores.jsonl_store import JsonlStore
from transcript_macro_analysis.topics.datacenter_capex import (
    DatacenterCapexMention,
    DatacenterCapexTopic,
)

source = JsonFileDataSource("data/raw")
topic = DatacenterCapexTopic()
llm = OpenAIClient(model="gpt-4o-mini")  # or OllamaClient for local
store = JsonlStore(
    "data/extractions",
    registry={topic.name: DatacenterCapexMention},
)
extractor = SectionLevelExtractor(llm=llm, topic=topic, store=store)

extractor.run(source.iter_pairs())  # cache-aware; safe to re-run
```

The store records every processed `(event_id, topic)` pair, so re-running
picks up where it left off.

## Common pitfalls

- **Asking the LLM for metadata it cannot know.** Never make `event_id`,
  `section_type`, or `section_name` required of the LLM — they are
  stamped by the extractor afterward.
- **Citation hallucination.** `sentiment.citations` must be verbatim
  substrings of the section text. The default prompt enforces this; if
  you customise `build_extraction_prompt`, preserve the rule.
- **Over-broad relevance filters.** `is_relevant` is an optimisation, not
  a correctness boundary. Err toward including borderline sections.
- **Schema drift.** If you rename or remove a `Mention` field, existing
  `data/extractions/{topic}.jsonl` lines will fail to deserialise. Bump
  `topic.name` (e.g. `pricing_power_v2`) to start a fresh store rather
  than mutating in place.
- **Implicit score direction.** State the direction explicitly in
  `description` (e.g. "Higher score = bullish on continued investment").
  Otherwise both the LLM and downstream aggregation can flip signs.
