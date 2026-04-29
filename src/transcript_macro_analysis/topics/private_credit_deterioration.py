from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

CreditSignal = Literal[
    "non_accruals",
    "watch_list",
    "pik",
    "defaults_or_losses",
    "recovery_rates",
    "nav_marks",
    "underwriting",
    "spread_widening",
    "other",
]

CreditDirection = Literal["deteriorating", "stable", "improving", "unclear"]


class PrivateCreditDeteriorationMention(SentimentMention):
    signal_type: CreditSignal | None = Field(
        default=None,
        description=(
            "Category of credit signal discussed: "
            "'non_accruals' (loans no longer earning interest), "
            "'watch_list' (loans flagged as elevated risk), "
            "'pik' (payment-in-kind / interest deferral rising), "
            "'defaults_or_losses' (realised defaults, write-offs, charge-offs), "
            "'recovery_rates' (proceeds from defaulted loans), "
            "'nav_marks' (mark-downs of fund NAV / investment values), "
            "'underwriting' (changes in lending standards or pace of deployment), "
            "'spread_widening' (pricing reflecting higher risk), "
            "'other'. Null if the statement does not address a specific signal."
        ),
    )
    direction: CreditDirection | None = Field(
        default=None,
        description=(
            "Direction of change for the discussed signal relative to prior "
            "periods: 'deteriorating' (worsening), 'stable', 'improving' "
            "(getting better), 'unclear'. Null if direction is not stated."
        ),
    )
    borrower_segment: str | None = Field(
        default=None,
        description=(
            "Which slice of the credit market is being discussed (e.g. "
            "'middle market', 'upper middle market', 'large cap', "
            "'small business', 'consumer credit', 'real estate credit', "
            "or a specific industry such as 'healthcare', 'software'). "
            "Null if not specified."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker provides numeric evidence — non-accrual "
            "ratios, default rates, PIK percentages, NAV mark changes, "
            "loss / recovery basis points, or specific dollar amounts."
        ),
    )


class PrivateCreditDeteriorationTopic(BaseSentimentTopic):
    name = "private_credit_deterioration"
    description = (
        "Credit-quality trajectory in the private-credit / direct-lending "
        "ecosystem: realised and forward-looking signals of deterioration "
        "(non-accruals, watch list, PIK, defaults, NAV marks, recovery rates, "
        "underwriting standards, spread widening). Most relevant for BDCs, "
        "private credit asset managers, banks with sponsor / leveraged "
        "exposure, alternative-asset platforms, and distressed-credit "
        "investors. Higher score = more aggressive deterioration of credit "
        "quality (regardless of whether it benefits or hurts the speaker's "
        "firm); lower score = stable or improving credit performance."
    )
    mention_schema = PrivateCreditDeteriorationMention

    def score_rubric(self) -> dict[int, str]:
        """Return the private-credit-deterioration score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = more deterioration in credit quality across the
            book; lower score = stable / improving credit performance.
        """
        return {
            -2: (
                "Strong credit performance. Losses minimal, NAV marks "
                "recovering, recovery rates above expectations, lender "
                "pricing power; underwriting environment favourable to "
                "lenders without quality compromise."
            ),
            -1: (
                "Stable to modestly improving credit. Defaults benign, "
                "non-accruals flat or down, modest tightening of "
                "underwriting; cautiously constructive tone."
            ),
            0: (
                "Mixed / net-neutral. Pockets of weakness offset by "
                "stability elsewhere; isolated loan issues acknowledged "
                "but not signalling a broader trend."
            ),
            1: (
                "Modest deterioration / early-stage stress. Slight rise in "
                "non-accruals, PIK, or watch-list balances; individual loan "
                "issues acknowledged; cautious forward guidance."
            ),
            2: (
                "Aggressive deterioration. Material rise in non-accruals, "
                "defaults, or PIK; multiple loans on watch list; NAV "
                "mark-downs; explicit guidance for higher losses or "
                "tightened underwriting in response to stress."
            ),
        }
