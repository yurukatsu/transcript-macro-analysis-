from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

CapexDirection = Literal["expanding", "on_plan", "trimming", "cutting", "unclear"]


class DatacenterCapexMention(SentimentMention):
    direction: CapexDirection | None = Field(
        default=None,
        description=(
            "Whether the company is expanding capex above plan, executing on "
            "plan, trimming / deferring projects, cutting or cancelling "
            "builds, or the speaker's stance is too vague to classify "
            "('unclear'). Null if the statement does not address execution "
            "pace at all."
        ),
    )
    bottleneck: str | None = Field(
        default=None,
        description=(
            "Named bottleneck or constraint cited by the speaker. Common "
            "values: 'GPU supply', 'power', 'permitting', 'land', 'cooling', "
            "'labor', 'supply chain', 'demand'. Null if no specific "
            "bottleneck is mentioned."
        ),
    )
    region: str | None = Field(
        default=None,
        description=(
            "Geographic scope of the capex commentary (e.g. 'US', 'EMEA', "
            "'APAC', 'global', or a specific country). Null if not specified."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker provides numeric evidence — capex dollars, "
            "growth rates, MW of capacity, GPU counts, or specific build "
            "timelines."
        ),
    )


class DatacenterCapexTopic(BaseSentimentTopic):
    name = "datacenter_capex"
    description = (
        "Datacenter / AI infrastructure capex execution: whether the "
        "company's stated build-out plan is on track, ahead of plan, "
        "or facing obstacles (GPU supply, power, permitting, demand "
        "softening, etc.). Most relevant for hyperscalers, AI infrastructure "
        "providers, REITs with datacenter exposure, and IT-services / "
        "semiconductor names that build or supply datacenter capacity. "
        "Higher score = more bullish on continued or accelerating "
        "investment; lower score = pausing, cutting, or facing material "
        "obstacles."
    )
    mention_schema = DatacenterCapexMention

    def score_rubric(self) -> dict[int, str]:
        """Return the datacenter-capex score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = on-plan or accelerating investment;
            lower score = trimming or pausing builds.
        """
        return {
            -2: (
                "Cutting datacenter capex sharply, pausing or cancelling "
                "planned builds. Explicit demand softening, project halts, "
                "guide-down, or a clear strategic retreat from infrastructure."
            ),
            -1: (
                "Trimming or deferring specific projects; cautious tone on "
                "payback / ROI; investment pace decelerating relative to "
                "prior plan."
            ),
            0: (
                "Mixed: some projects on plan, others deferred; net-neutral "
                "commentary on execution; or balanced acknowledgement of "
                "obstacles offset by continued investment elsewhere."
            ),
            1: (
                "On plan or modestly raising guidance. Demand visibility "
                "solid, build-out proceeding as guided, manageable bottlenecks."
            ),
            2: (
                "Aggressive expansion above plan. Capacity-constrained, "
                "demand exceeds supply, pulling forward investments, or "
                "raising capex guidance materially."
            ),
        }
