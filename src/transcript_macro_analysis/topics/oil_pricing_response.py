from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

OilCostChannel = Literal[
    "fuel_surcharge",
    "list_price",
    "contract_repricing",
    "freight_adjustment",
    "energy_pass_through",
    "other",
]

PassThroughMode = Literal["absorb", "partial", "full", "preemptive", "unclear"]

ElasticitySignal = Literal[
    "pushback",
    "trade_down",
    "no_volume_impact",
    "unclear",
]


class OilPricingResponseMention(SentimentMention):
    oil_cost_channel: OilCostChannel | None = Field(
        default=None,
        description=(
            "Mechanism the company uses (or contemplates) to recover "
            "oil / fuel / energy cost increases: 'fuel_surcharge' "
            "(explicit fuel / energy surcharge tied to a benchmark), "
            "'list_price' (broad list-price increase attributable to "
            "oil / energy inflation), 'contract_repricing' (renegotiating "
            "B2B contract terms or indexation), 'freight_adjustment' "
            "(rate increases on logistics / shipping driven by fuel), "
            "'energy_pass_through' (regulated or formula-based "
            "pass-through, e.g. utilities, chemicals), 'other'. Null "
            "if no specific channel is named."
        ),
    )
    pass_through_mode: PassThroughMode | None = Field(
        default=None,
        description=(
            "How the company is handling the oil-driven cost change "
            "relative to customer pricing: 'absorb' (eat margin, hold "
            "prices), 'partial' (recover some, absorb the rest), "
            "'full' (fully recover via pricing on a normal cycle), "
            "'preemptive' (price moves ahead of oil-cost moves, or "
            "broader / repeated actions), 'unclear'."
        ),
    )
    lag_months: float | None = Field(
        default=None,
        description=(
            "Stated lag in months between oil / fuel / energy cost move "
            "and the company's price move (e.g. 'fuel surcharge resets "
            "monthly' ≈ 1, 'next contract cycle' ≈ 3). Null if no "
            "specific lag is mentioned."
        ),
    )
    elasticity_signal: ElasticitySignal | None = Field(
        default=None,
        description=(
            "Demand response to oil-driven pricing actions: "
            "'pushback' (customers resisting fuel surcharges or "
            "oil-linked increases), 'trade_down' (mix shift away "
            "from fuel-intensive offerings), 'no_volume_impact' "
            "(price held without elasticity drag), 'unclear'. "
            "Null if elasticity is not discussed."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker provides numeric evidence — surcharge "
            "rates, basis points, dollar / EPS impact, or specific "
            "time horizons tied to the oil-cost response."
        ),
    )


class OilPricingResponseTopic(BaseSentimentTopic):
    name = "oil_pricing_response"
    description = (
        "Pricing actions taken (or planned) specifically in response "
        "to oil / fuel / energy cost moves — fuel surcharges, oil-"
        "linked list-price actions, contract re-indexation, freight "
        "rate adjustments, regulated energy pass-through. A focused "
        "sister to ``pricing_power``: only emit a mention when the "
        "cost driver behind the pricing action is explicitly oil, "
        "fuel, diesel, jet fuel, bunker, natural gas, electricity, "
        "or a downstream petrochemical input. Higher score = "
        "broader, faster, more confident oil-cost pricing actions "
        "with retained pricing power; lower score = absorbing oil "
        "costs without a pricing response, often citing customer "
        "pushback or contract limits."
    )
    mention_schema = OilPricingResponseMention

    def score_rubric(self) -> dict[int, str]:
        """Return the oil-pricing-response score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = broader / faster / more confident pricing
            actions tied to oil cost moves; lower score = absorbing
            oil costs with margin compression, no pricing reaction.
        """
        return {
            -2: (
                "Fully absorbing oil-driven cost increases. No fuel "
                "surcharge or list-price response; explicit margin "
                "compression attributed to oil / fuel / energy with "
                "no plan to pass through."
            ),
            -1: (
                "Limited oil-cost pricing response. Selective "
                "surcharges only, or pricing recovery lagging oil "
                "moves by more than 2 quarters; cautious about "
                "customer pushback on fuel-linked increases."
            ),
            0: (
                "Mixed. Partial oil-cost recovery via existing "
                "surcharge formulas or selective contract repricing; "
                "net-neutral commentary on oil-cost recovery vs. "
                "elasticity."
            ),
            1: (
                "Recovering most oil-cost increases on a normal "
                "cycle (~1-2 quarters lag) via surcharges, list-"
                "price actions, or formula-based pass-through, with "
                "manageable demand impact."
            ),
            2: (
                "Aggressive, pre-emptive oil-cost pricing. Dynamic "
                "fuel surcharges, multiple list-price actions tied "
                "to oil, or contract re-indexation to crude / fuel "
                "benchmarks — pricing power retained, no volume-"
                "loss concern."
            ),
        }
