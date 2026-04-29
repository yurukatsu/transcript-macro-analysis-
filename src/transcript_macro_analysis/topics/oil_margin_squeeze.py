from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

OilCostType = Literal[
    "crude_oil",
    "diesel",
    "jet_fuel",
    "bunker",
    "natural_gas",
    "petrochemicals",
    "electricity",
    "logistics",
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


class OilMarginSqueezeMention(SentimentMention):
    oil_cost_type: OilCostType | None = Field(
        default=None,
        description=(
            "Specific oil-linked input the speaker discusses: "
            "'crude_oil' (raw crude exposure), 'diesel' (trucking, "
            "rail, off-road fuel), 'jet_fuel', 'bunker' (marine "
            "fuel), 'natural_gas', 'petrochemicals' (downstream "
            "feedstocks: ethylene, propylene, plastics, packaging), "
            "'electricity' (when explicitly tied to oil / gas / "
            "fuel pricing), 'logistics' (freight rates whose "
            "movement is attributed to fuel cost), 'other'. Null "
            "if no specific input is named."
        ),
    )
    hedge_status: HedgeStatus | None = Field(
        default=None,
        description=(
            "Hedging position against the oil-linked exposure: "
            "'heavily_hedged' (most exposure locked in / forward-"
            "purchased), 'partially_hedged' (laddered or partial "
            "coverage), 'unhedged' (fully exposed to spot crude / "
            "fuel prices), 'rolling_off' (existing hedges expiring "
            "soon — earnings inflexion ahead), 'unclear'. Null if "
            "hedging is not discussed."
        ),
    )
    margin_outlook: MarginOutlook | None = Field(
        default=None,
        description=(
            "Forward margin guidance attached to this oil-cost / "
            "hedge discussion: 'compression' (gross or operating "
            "margin down due to oil), 'stable', 'recovery' (margins "
            "rebuilding as oil hedges or pricing catches up), "
            "'expansion' (oil tailwind benefiting margins), "
            "'unclear'. Null if no margin guidance is given."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker quantifies the oil-cost / hedge / "
            "margin impact — basis points, dollar / EPS impact, "
            "barrel-price assumptions, hedge ratios, or specific "
            "roll-off timing."
        ),
    )


class OilMarginSqueezeTopic(BaseSentimentTopic):
    name = "oil_margin_squeeze"
    description = (
        "Margin pressure specifically attributable to oil / fuel / "
        "energy input costs and the hedging position governing that "
        "exposure. A focused sister to ``cost_hedging_margin``: "
        "only emit a mention when the cost driver behind the margin "
        "or hedge commentary is explicitly oil, fuel (diesel / jet / "
        "bunker), natural gas, downstream petrochemicals, or "
        "fuel-linked logistics / electricity. Higher score = more "
        "severe oil-driven margin compression (rising fuel costs, "
        "hedges rolling off, guide-down attributed to oil); lower "
        "score = stable / recovering margins with oil hedges intact "
        "or oil tailwind helping margins."
    )
    mention_schema = OilMarginSqueezeMention

    def score_rubric(self) -> dict[int, str]:
        """Return the oil-margin-squeeze score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = more severe margin pressure tied to oil
            costs (hedges rolling off, guide-down attributed to oil
            / fuel); lower score = stable / recovering margins, oil
            hedges providing protection, or oil tailwind benefit.
        """
        return {
            -2: (
                "Oil tailwind. Fuel / crude / energy costs declining "
                "or locked in low via long-dated hedges; explicit "
                "margin expansion attributed to lower oil-linked "
                "input costs."
            ),
            -1: (
                "Stable to modestly improving margins despite oil "
                "moves. Hedges providing buffer; oil-linked cost "
                "pressure manageable on the current mix."
            ),
            0: (
                "Mixed. Partial oil hedge coverage; some oil-linked "
                "inputs up, others down or offset by pricing; net-"
                "neutral commentary on oil-driven margin impact."
            ),
            1: (
                "Margin compression underway from oil / fuel / "
                "energy costs not fully offset by hedges or pricing; "
                "modest guide-down or cautious forward margin "
                "commentary tied explicitly to oil."
            ),
            2: (
                "Severe oil-driven margin compression. Multiple "
                "oil-linked inputs up, hedges rolling off into spot "
                "crude / fuel exposure, or explicit guide-down / "
                "material gross-margin shortfall attributed to oil "
                "or fuel costs."
            ),
        }
