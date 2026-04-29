from typing import Literal

from pydantic import Field

from ..core.sentiment import BaseSentimentTopic, SentimentMention

RiskTheme = Literal[
    "hormuz",
    "mideast",
    "russia_ukraine",
    "supply_chain",
    "oil_volatility",
    "tariffs",
    "other",
]

UncertaintyLanguage = Literal["high", "medium", "low", "none"]


class OilGeopoliticalRiskMention(SentimentMention):
    risk_theme: RiskTheme | None = Field(
        default=None,
        description=(
            "Which geopolitical / oil-risk theme the speaker is "
            "addressing: 'hormuz' (Strait of Hormuz, tanker routing), "
            "'mideast' (broader Iran / Israel / Gulf tensions), "
            "'russia_ukraine' (sanctions, energy disruption from "
            "the war), 'supply_chain' (general logistics or input "
            "disruption tied to geopolitics), 'oil_volatility' "
            "(crude / fuel price swings without a named cause), "
            "'tariffs' (trade-policy related cost shocks), 'other'. "
            "Null if no specific theme is identified."
        ),
    )
    uncertainty_language: UncertaintyLanguage | None = Field(
        default=None,
        description=(
            "Strength of forward-looking uncertainty signal in the "
            "speaker's wording: 'high' (multiple hedging words — "
            "'volatile', 'limited visibility', 'monitoring closely', "
            "'difficult to predict'), 'medium' (single hedging word "
            "or scenario language), 'low' (confident / matter-of-"
            "fact tone), 'none' (no forward-looking uncertainty "
            "language). Null if not applicable."
        ),
    )
    is_quantitative: bool = Field(
        default=False,
        description=(
            "True if the speaker quantifies the geopolitical / oil "
            "risk impact — scenario dollar / EPS sensitivity, "
            "barrel-price assumptions, named exposure percentages, "
            "or specific cost / volume impact."
        ),
    )


class OilGeopoliticalRiskTopic(BaseSentimentTopic):
    name = "oil_geopolitical_risk"
    description = (
        "Management's expressed concern about oil-price and broader "
        "geopolitical risk (Iran-US / Hormuz, Middle East, "
        "Russia-Ukraine, sanctions, tariffs, supply-chain disruption). "
        "Pairs ECB-style risk-language tracking with quantitative "
        "scenario disclosure: how loudly does the speaker flag the "
        "risk, and do they translate it into numbers? Higher score = "
        "explicit, urgent concern with concrete actions or guide-"
        "downs; lower score = no mention, dismissive, or framed as "
        "immaterial. Direction is sentiment-of-risk, not direction-"
        "of-oil-price — an oil producer flagging upside risk and an "
        "airline flagging downside risk both score high here."
    )
    mention_schema = OilGeopoliticalRiskMention

    def score_rubric(self) -> dict[int, str]:
        """Return the oil-geopolitical-risk score rubric.

        Returns:
            Mapping from score (-2..+2) to its anchor description.
            Higher score = stronger / more urgent concern about
            oil-price and geopolitical risk; lower score = no concern
            or explicit dismissal of the risk's relevance.
        """
        return {
            -2: (
                "No mention or explicit dismissal. Speaker rejects "
                "geopolitical / oil risk as a meaningful driver of "
                "the outlook (e.g. 'no impact', 'fully insulated')."
            ),
            -1: (
                "Risk acknowledged briefly and deemed immaterial. "
                "Mentioned in passing without scenario language or "
                "guide changes."
            ),
            0: (
                "Acknowledged but balanced. Some uncertainty "
                "language ('monitoring', 'watching closely') without "
                "concrete actions or guide changes; risk framed as "
                "one of several factors."
            ),
            1: (
                "Active concern. Speaker discusses scenarios or "
                "quantifies a sensitivity, has begun pre-emptive "
                "actions (re-routing, stockpiling, hedging), or "
                "uses multiple uncertainty / volatility words."
            ),
            2: (
                "Strong, urgent warning. Explicit guide-down or "
                "concrete operating change attributed to oil / "
                "geopolitical risk; named scenario impact (dollar, "
                "EPS, barrel) called out as material."
            ),
        }
