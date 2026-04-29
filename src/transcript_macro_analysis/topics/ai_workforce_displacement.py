from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

DisplacementStatus = Literal[
    "implementing",
    "planning",
    "augmentation_only",
    "no_displacement",
    "unclear",
]


class AIWorkforceDisplacementMention(SentimentMention):
    status: DisplacementStatus | None = Field(
        default=None,
        description=(
            "How the company is treating AI vs. its workforce: "
            "'implementing' (active layoffs / hiring freezes tied to AI), "
            "'planning' (stated future reduction), "
            "'augmentation_only' (AI tools deployed but workers retained), "
            "'no_displacement' (explicit commitment not to reduce headcount), "
            "'unclear' (stance not deducible). Null if the statement does "
            "not address workforce impact at all."
        ),
    )
    affected_function: str | None = Field(
        default=None,
        description=(
            "Which job function or business area is being affected, e.g. "
            "'customer service', 'back office', 'software engineering', "
            "'sales', 'consulting'. Null if not specified."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker provides numeric evidence — headcount "
            "change, percentage reductions, dollar savings, productivity "
            "uplift, or specific role counts."
        ),
    )


class AIWorkforceDisplacementTopic(BaseSentimentTopic):
    name = "ai_workforce_displacement"
    description = (
        "Whether and how aggressively the company is replacing human labour "
        "with AI — i.e. the realised or planned reduction of employment "
        "opportunities driven by AI deployment. Higher score = more "
        "aggressive displacement (active layoffs, planned headcount cuts, "
        "explicit AI-driven productivity targets); lower score = AI used "
        "only to augment workers, or commitment to maintain / grow "
        "headcount despite AI."
    )
    mention_schema = AIWorkforceDisplacementMention

    def score_rubric(self) -> dict[int, str]:
        """Return the AI-workforce-displacement score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = more AI-driven displacement underway or planned;
            lower score = AI used to augment workers without reducing roles.
        """
        return {
            -2: (
                "Explicit commitment to maintain or grow headcount despite "
                "AI. AI framed as a tool to expand capacity per worker, not "
                "reduce roles. May include named hiring plans alongside AI "
                "deployment."
            ),
            -1: (
                "AI deployed primarily to augment workers; headcount stable "
                "or modestly growing in affected functions. No reduction "
                "tied to AI."
            ),
            0: (
                "Mixed signals: some roles automated but offset by hiring "
                "elsewhere, or balanced / non-committal commentary on "
                "AI's effect on the workforce."
            ),
            1: (
                "Active or planned workforce reduction in specific "
                "functions tied to AI productivity. Hiring slowed or paused "
                "in affected areas, even if not yet large."
            ),
            2: (
                "Aggressive AI-driven workforce reduction. Explicit layoffs, "
                "structural restructuring, or quantified headcount targets "
                "(e.g. 'X% reduction', 'replacing N roles') driven by AI "
                "deployment."
            ),
        }
