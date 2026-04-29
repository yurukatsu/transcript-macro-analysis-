from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

CostDriver = Literal[
    "energy",
    "fuel",
    "logistics",
    "raw_materials",
    "labor",
    "tariffs",
    "other",
]

HedgeStatus = Literal[
    "heavily_hedged",
    "partially_hedged",
    "unhedged",
    "rolling_off",
    "unclear",
]

MarginOutlook = Literal[
    "compression",
    "stable",
    "recovery",
    "expansion",
    "unclear",
]


class CostHedgingMarginMention(SentimentMention):
    cost_driver: CostDriver | None = Field(
        default=None,
        description=(
            "Which input cost the speaker is discussing: 'energy' "
            "(electricity / power), 'fuel' (oil-linked: diesel, jet "
            "fuel, bunker), 'logistics' (freight, shipping rates), "
            "'raw_materials' (commodities, chemicals, packaging), "
            "'labor' (wages, benefits), 'tariffs', 'other'. Null if "
            "not specified."
        ),
    )
    hedge_status: HedgeStatus | None = Field(
        default=None,
        description=(
            "Hedging position the speaker describes: 'heavily_hedged' "
            "(most exposure locked in / forward-purchased), "
            "'partially_hedged' (laddered or partial coverage), "
            "'unhedged' (fully exposed to spot), 'rolling_off' "
            "(existing hedges expiring soon — earnings inflexion ahead), "
            "'unclear'. Null if hedging is not discussed."
        ),
    )
    margin_outlook: MarginOutlook | None = Field(
        default=None,
        description=(
            "Forward margin guidance attached to this cost / hedge "
            "discussion: 'compression' (gross or operating margin "
            "down), 'stable', 'recovery' (margins rebuilding from a "
            "trough), 'expansion' (margins above prior period), "
            "'unclear'. Null if no margin guidance is given."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker quantifies the cost / hedge / margin "
            "impact — basis points, dollar / EPS impact, hedge ratios, "
            "or specific roll-off timing."
        ),
    )


class CostHedgingMarginTopic(BaseSentimentTopic):
    name = "cost_hedging_margin"
    description = (
        "Input-cost mix, hedging stance, and the resulting margin "
        "trajectory. Captures where the cost pressure originates "
        "(energy / fuel / logistics / raw materials / labor / tariffs), "
        "how much of it the company has locked in via hedges or forward "
        "purchases, and the gross / operating margin outlook that falls "
        "out of those two. Sister topic to ``pricing_power``: pricing "
        "captures the revenue-side response, this captures the "
        "cost / hedge structure on the supply side. Higher score = more "
        "severe margin pressure (rising costs, hedges rolling off, "
        "guide-down); lower score = stable / recovering margins with "
        "hedges providing a buffer."
    )
    mention_schema = CostHedgingMarginMention

    def score_rubric(self) -> dict[int, str]:
        """Return the cost-hedging-margin score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = more severe margin pressure (rising costs,
            hedges rolling off, guide-down); lower score = stable or
            recovering margins with hedges providing protection.
        """
        return {
            -2: (
                "Margin tailwind. Costs declining or locked in low via "
                "hedges; explicit margin expansion ahead, with hedge "
                "coverage extending well past the next reset."
            ),
            -1: (
                "Margins stable to modestly recovering. Hedges providing "
                "buffer; input cost pressure manageable on the current "
                "cost mix."
            ),
            0: (
                "Mixed. Some inputs up, some down; partial hedge "
                "coverage; net-neutral margin commentary or limited "
                "visibility."
            ),
            1: (
                "Margin compression underway. Rising input costs not "
                "fully offset by hedges or pricing; modest guide-down "
                "or cautious forward margin commentary."
            ),
            2: (
                "Severe margin compression. Multiple cost drivers up, "
                "hedges rolling off into spot exposure, explicit guide-"
                "down or material gross-margin shortfall called out."
            ),
        }
