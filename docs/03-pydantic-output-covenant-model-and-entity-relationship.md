# Pydantic Output & Covenant Entity Relationship

## Introduction

This document defines the structured output contracts in `schemas/risk_report.py` and the deterministic covenant evaluation fields produced by `evaluate_credit_covenants()` in `src/tools_rag_agent.py`. Together, they enforce type safety, whitelist allowed demo tickers, constrain risk categories and actions, and supply exact covenant metrics to downstream workflows.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures are synthetic demonstration data created for architectural and workflow validation.

---

## Entity-Relationship Diagram

```mermaid
%%{init: {
  'theme': 'base',
  'themeVariables': {
    'fontFamily': 'Segoe UI, Inter, sans-serif',
    'fontSize': '13px',
    'primaryColor': '#E8F0EB',
    'primaryTextColor': '#1B2E24',
    'primaryBorderColor': '#52796F',
    'lineColor': '#354F52',
    'secondaryColor': '#F4F8F6',
    'tertiaryColor': '#DCEAE2',
    'actorBkg': '#E8F0EB',
    'actorBorder': '#52796F',
    'actorTextColor': '#1B2E24',
    'actorLineColor': '#6B9080',
    'signalColor': '#2F4858',
    'signalTextColor': '#1B2E24',
    'labelBoxBkgColor': '#F4F8F6',
    'labelBoxBorderColor': '#84A98C',
    'labelTextColor': '#1B2E24',
    'loopTextColor': '#1B2E24',
    'noteBkgColor': '#E8F0EB',
    'noteBorderColor': '#52796F',
    'noteTextColor': '#1B2E24',
    'activationBkgColor': '#D8E8DF',
    'activationBorderColor': '#52796F',
    'sequenceNumberColor': '#FFFFFF'
  }
}}%%
erDiagram
    EARNINGS_RISK_REPORT {
        string company_ticker "FBRK, CNTS, NWND"
        string quarter
        int overall_risk_score "1 to 10"
        string executive_summary
        string portfolio_action "Hold, Trim_Exposure, Hedge_FX, Escalate_Review"
    }
    RISK_FACTOR {
        string category "Liquidity, Regulatory, SupplyChain, FX_Macro, Governance"
        string severity "Low, Medium, High, Critical"
        string evidence_quote
        string mitigation_note
    }
    COVENANT_EVALUATION {
        float net_debt_millions
        float net_leverage_ratio
        float leverage_headroom
        float liquidity_buffer_millions
        float liquidity_cushion_millions
        float revolver_utilization_pct
        bool clean_down_trigger_breached
        bool covenant_compliant
    }

    EARNINGS_RISK_REPORT ||--o{ RISK_FACTOR : "contains top_risks"
    EARNINGS_RISK_REPORT ||--|| COVENANT_EVALUATION : "grounded by deterministic ratios"
```

---

## Contract & Covenant Field Reference

### `EarningsRiskReport` & `RiskFactor` (`schemas/risk_report.py`)
* **`company_ticker` (`AllowedDemoTicker`):** Constrained to `Literal["FBRK", "CNTS", "NWND"]` so only approved demo issuers appear in outputs.
* **`quarter` (`str`):** Fiscal reporting period (such as `"Q3 2026"`).
* **`overall_risk_score` (`int`):** Required integer bounded between `1` and `10` (`ge=1, le=10`).
* **`executive_summary` (`str`):** Concise summary of credit health, covenant standing, and key risks.
* **`top_risks` (`list[RiskFactor]`):** Array of discrete risk items, where each `RiskFactor` contains:
  * `category`: `"Liquidity"`, `"Regulatory"`, `"SupplyChain"`, `"FX_Macro"`, or `"Governance"`
  * `severity`: `"Low"`, `"Medium"`, `"High"`, or `"Critical"`
  * `evidence_quote`: Verbatim supporting snippet from the filing
  * `mitigation_note`: Actionable risk-mitigation guidance
* **`portfolio_action` (`Literal`):** Restricted to `"Hold"`, `"Trim_Exposure"`, `"Hedge_FX"`, or `"Escalate_Review"`.

### `COVENANT_EVALUATION` (`evaluate_credit_covenants` in `src/tools_rag_agent.py`)
* **`net_debt_millions`:** `round(total_debt_millions - cash_millions, 2)`
* **`net_leverage_ratio` & `leverage_headroom`:** `round(net_debt / ttm_ebitda_millions, 2)` and `round(max_net_leverage - net_leverage, 2)`
* **`liquidity_buffer_millions` & `liquidity_cushion_millions`:** `round(cash_millions + (revolver_limit_millions - revolver_drawn_millions), 2)` and `round(liquidity_buffer - min_liquidity_millions, 2)`
* **`revolver_utilization_pct` & `clean_down_trigger_breached`:** `round((revolver_drawn_millions / revolver_limit_millions) * 100, 1)` and boolean flag `revolver_util_pct > 80.0`
* **`covenant_compliant`:** `net_leverage <= max_net_leverage and liquidity_buffer >= min_liquidity_millions`

### Strict Schema Normalization (`_strict_schema`)
`_strict_schema()` sets `additionalProperties: false` on both the root schema and every object entry in `$defs` (`RiskFactor`), ensuring compatibility with Foundry's `strict: True` JSON Schema enforcement.