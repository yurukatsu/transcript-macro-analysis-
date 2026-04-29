"""Shared registries and helpers for ``scripts/run_*.py`` and ``scripts/inspect_*.py``.

To add a new topic to the CLI:

1. Implement the topic class under
   ``src/transcript_macro_analysis/topics/<your_topic>.py`` (see
   ``docs/adding_topics.md``).
2. Add a member to :class:`TopicName` and an entry to
   :data:`TOPIC_REGISTRY` here. The scripts pick up the new entry
   automatically — no script edits needed.
"""

from enum import Enum

from transcript_macro_analysis.core.extractor import BaseExtractor
from transcript_macro_analysis.core.schema import BaseMention
from transcript_macro_analysis.core.topic import BaseTopic
from transcript_macro_analysis.extractors.section_extractor import SectionLevelExtractor
from transcript_macro_analysis.extractors.transcript_extractor import (
    TranscriptLevelExtractor,
)
from transcript_macro_analysis.topics.ai_workforce_displacement import (
    AIWorkforceDisplacementMention,
    AIWorkforceDisplacementTopic,
)
from transcript_macro_analysis.topics.cost_hedging_margin import (
    CostHedgingMarginMention,
    CostHedgingMarginTopic,
)
from transcript_macro_analysis.topics.datacenter_capex import (
    DatacenterCapexMention,
    DatacenterCapexTopic,
)
from transcript_macro_analysis.topics.oil_geopolitical_risk import (
    OilGeopoliticalRiskMention,
    OilGeopoliticalRiskTopic,
)
from transcript_macro_analysis.topics.oil_margin_squeeze import (
    OilMarginSqueezeMention,
    OilMarginSqueezeTopic,
)
from transcript_macro_analysis.topics.oil_pricing_response import (
    OilPricingResponseMention,
    OilPricingResponseTopic,
)
from transcript_macro_analysis.topics.pricing_power import (
    PricingPowerMention,
    PricingPowerTopic,
)
from transcript_macro_analysis.topics.private_credit_deterioration import (
    PrivateCreditDeteriorationMention,
    PrivateCreditDeteriorationTopic,
)


class TopicName(str, Enum):
    """Enum keys for :data:`TOPIC_REGISTRY`. CLI ``--topic`` choices derive from this."""

    ai_workforce_displacement = "ai_workforce_displacement"
    cost_hedging_margin = "cost_hedging_margin"
    datacenter_capex = "datacenter_capex"
    oil_geopolitical_risk = "oil_geopolitical_risk"
    oil_margin_squeeze = "oil_margin_squeeze"
    oil_pricing_response = "oil_pricing_response"
    pricing_power = "pricing_power"
    private_credit_deterioration = "private_credit_deterioration"


class Scope(str, Enum):
    """Granularity at which the LLM sees the transcript."""

    section = "section"
    transcript = "transcript"


TOPIC_REGISTRY: dict[TopicName, tuple[type[BaseTopic], type[BaseMention]]] = {
    TopicName.ai_workforce_displacement: (
        AIWorkforceDisplacementTopic,
        AIWorkforceDisplacementMention,
    ),
    TopicName.cost_hedging_margin: (
        CostHedgingMarginTopic,
        CostHedgingMarginMention,
    ),
    TopicName.datacenter_capex: (DatacenterCapexTopic, DatacenterCapexMention),
    TopicName.oil_geopolitical_risk: (
        OilGeopoliticalRiskTopic,
        OilGeopoliticalRiskMention,
    ),
    TopicName.oil_margin_squeeze: (
        OilMarginSqueezeTopic,
        OilMarginSqueezeMention,
    ),
    TopicName.oil_pricing_response: (
        OilPricingResponseTopic,
        OilPricingResponseMention,
    ),
    TopicName.pricing_power: (PricingPowerTopic, PricingPowerMention),
    TopicName.private_credit_deterioration: (
        PrivateCreditDeteriorationTopic,
        PrivateCreditDeteriorationMention,
    ),
}

EXTRACTOR_BY_SCOPE: dict[Scope, type[BaseExtractor]] = {
    Scope.section: SectionLevelExtractor,
    Scope.transcript: TranscriptLevelExtractor,
}
