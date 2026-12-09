"""
Domain Data Contracts for Institutional Earnings Risk Analysis.

Defines strict Pydantic v2 models that serve a dual purpose:
1. Compile into a deterministic JSON Schema enforced by Azure OpenAI's Structured Outputs
   (`strict: True`) so the LLM cannot hallucinate arbitrary keys or free-form prose.
2. Validate and deserialize the model's raw response payload into strongly typed Python
   objects before downstream portfolio workflows consume the data.
"""

# Import Literal so we can lock fields to fixed string choices instead of open text.
from typing import Literal

# Import BaseModel and Field from Pydantic v2 to define schemas, constraints, and validation rules.
from pydantic import BaseModel, Field

# Whitelist guardrail enforced at the schema level: restricts output to approved synthetic
# demo entities (Fabrikam, Contoso, Northwind) so the agent only outputs supported tickers.
AllowedDemoTicker = Literal["FBRK", "CNTS", "NWND"]


class RiskFactor(BaseModel):
    """Represents a single discrete, verifiable risk vector extracted from an earnings release."""

    # Constrained taxonomy ensures consistent risk bucketing across quarters and issuers.
    category: Literal["Liquidity", "Regulatory", "SupplyChain", "FX_Macro", "Governance"]

    # Lock severity to four standard tiers so downstream alerts and sorting stay predictable.
    severity: Literal["Low", "Medium", "High", "Critical"]

    # Forces the model to anchor its classification in verbatim source text, mitigating hallucination.
    evidence_quote: str = Field(
        ...,
        description="Exact supporting snippet from the filing.",
    )

    # Stores recommended action or risk-mitigation guidance for this specific risk item.
    mitigation_note: str


class EarningsRiskReport(BaseModel):
    """Top-level structured deliverable returned to portfolio managers and risk committees."""

    # Enforces that the reported issuer matches one of the whitelisted demo tickers.
    company_ticker: AllowedDemoTicker

    # Captures the reporting period being evaluated (for example, "Q3 2026").
    quarter: str

    # Bounded quantitative score (1–10) enabling automated threshold alerts and sorting;
    # `...` marks it required, and `ge=1, le=10` enforces the inclusive range.
    overall_risk_score: int = Field(..., ge=1, le=10)

    # Concise high-level summary of earnings and credit covenant findings for stakeholders.
    executive_summary: str

    # Ordered list of structured RiskFactor objects extracted from the issuer's filing.
    top_risks: list[RiskFactor]

    # Actionable institutional decision enum mapped directly to downstream desk workflows.
    portfolio_action: Literal["Hold", "Trim_Exposure", "Hedge_FX", "Escalate_Review"]
