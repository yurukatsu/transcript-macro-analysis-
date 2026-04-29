from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

PassThroughMode = Literal["absorb", "partial", "full", "preemptive", "unclear"]

ElasticitySignal = Literal[
    "pushback",
    "trade_down",
    "no_volume_impact",
    "unclear",
]


class PricingPowerMention(SentimentMention):
    cost_driver: str | None = Field(
        default=None,
        description=(
            "Primary input cost being discussed by the speaker, e.g. "
            "'oil/energy', 'fuel', 'tariffs', 'labor', 'commodities', "
            "'freight', 'raw materials'. Null if not specified."
        ),
    )
    pass_through_mode: PassThroughMode | None = Field(
        default=None,
        description=(
            "How the company is handling the cost change relative to "
            "customer pricing: 'absorb' (eat margin, hold prices), "
            "'partial' (pass through some, absorb the rest), "
            "'full' (fully recover via pricing on a normal cycle), "
            "'preemptive' (price increases ahead of cost increases or "
            "broader / multiple list-price actions), 'unclear'."
        ),
    )
    lag_months: float | None = Field(
        default=None,
        description=(
            "Stated lag in months between input cost change and the "
            "company's price change (e.g. 'next contract cycle' ≈ 3, "
            "'mid-quarter' ≈ 1.5). Null if no specific lag is mentioned."
        ),
    )
    elasticity_signal: ElasticitySignal | None = Field(
        default=None,
        description=(
            "Demand-side response to pricing actions: "
            "'pushback' (customers resisting, volume softening), "
            "'trade_down' (mix shift to cheaper SKUs / tiers), "
            "'no_volume_impact' (price held without elasticity drag), "
            "'unclear'. Null if elasticity is not discussed."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker provides numeric evidence — pricing "
            "percentages, basis points, dollar/EPS impact, or specific "
            "time horizons."
        ),
    )


class PricingPowerTopic(BaseSentimentTopic):
    name = "pricing_power"
    description = (
        "Companies' ability and willingness to pass input-cost increases "
        "through to customers — pricing actions, list-price changes, the "
        "lag between cost moves and price moves, and the demand "
        "elasticity that pricing actions encounter. Especially relevant "
        "when energy / oil / commodity inflation is in play (e.g. "
        "Iran-US tensions, OPEC moves). Higher score = broader, faster, "
        "more confident pricing actions with retained pricing power; "
        "lower score = absorbing costs with margin compression and / or "
        "demand-elasticity concerns blocking pass-through."
    )
    mention_schema = PricingPowerMention

    def score_rubric(self) -> dict[int, str]:
        """Return the pricing-power score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = broader / faster / more confident pricing
            actions; lower score = absorbing costs and accepting margin
            compression, often citing customer pushback.
        """
        return {
            -2: (
                "Fully absorbing input cost increases. Explicit margin "
                "compression or guide-down with no plan to pass through; "
                "or pricing held flat because of severe customer pushback "
                "/ trade-down."
            ),
            -1: (
                "Largely absorbing. Passing through only modestly or with "
                "significant lag (more than 2 quarters); cautious about "
                "elasticity, taking selective rather than broad action."
            ),
            0: (
                "Mixed or balanced. Partial pass-through, or net-neutral "
                "commentary on pricing vs. costs; some volume softness "
                "offsetting the price benefit."
            ),
            1: (
                "Passing through most cost increases on a normal cycle "
                "(~1-2 quarters lag), with manageable demand impact; "
                "pricing power broadly intact."
            ),
            2: (
                "Aggressive, pre-emptive pricing actions or multiple "
                "list-price increases. Explicit retained pricing power, "
                "no volume-loss concern; speaker frames pricing as a "
                "strength, not a defensive response."
            ),
        }
