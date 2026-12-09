# Solution Architecture

End-to-end architectural reference for the **Foundry Earnings Risk Agent** (`Foundry-Earnings-Risk-Agent`), covering how Microsoft Azure AI Foundry, ticker-tagged vector store retrieval, deterministic Python covenant calculations, and strict Pydantic v2 schemas work together.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures are synthetic demonstration data created for architectural and workflow validation.

## System Architecture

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
flowchart TB
    subgraph Channels["Client & Automation Channels"]
        CS["Copilot Studio - Portfolio Risk Copilot"]
        PA["Power Automate / Logic Apps / Custom Connectors"]
        CLI["Python Scripts & CLI - provision / eval_and_trace"]
    end

    subgraph Bridge["Integration & Guardrail Layer"]
        API["FastAPI REST Bridge - src/api_server.py"]
        SCHEMA["Pydantic v2 Data Contracts - schemas/risk_report.py"]
    end

    subgraph Foundry["Microsoft Azure AI Foundry"]
        AUTH["DefaultAzureCredential - Entra ID / RBAC"]
        AGENT_RAG["earnings-risk-analyst-rag - gpt-5-mini + Strict Schema"]
        AGENT_BASE["earnings-risk-analyst - Direct Filing Analyzer"]
        VS[("Persistent Vector Store whitelisted-issuers-q3-2026")]
        EVAL["Foundry Evaluators & OpenTelemetry Spans"]
    end

    subgraph Compute["Deterministic Execution & Data"]
        MATH["evaluate_credit_covenants - Python Ratio Engine"]
        DATA[("Q3 2026 Filings FBRK, CNTS, NWND")]
    end

    CS --> API
    PA --> API
    API --> SCHEMA
    API --> AUTH
    CLI --> AUTH
    AUTH --> AGENT_RAG
    AUTH --> AGENT_BASE
    AGENT_RAG -->|"file_search"| VS
    VS --- DATA
    AGENT_RAG -->|"function_call"| API
    API --> MATH
    MATH --> API
    CLI --> EVAL
```

## Detailed Sequence & Schema Specifications

* [**Ticker-Scoped RAG & Deterministic Covenant Sequence**](./02-ticker-scoped-rag-deterministic-covenant-sequence.md) — Step-by-step runtime interaction between the caller, `earnings-risk-analyst-rag`, the ticker-tagged vector store, and `evaluate_credit_covenants()`.

* [**Pydantic Output & Covenant Entity Relationship**](./03-pydantic-output-covenant-model-and-entity-relationship.md) — Entity-relationship model, strict JSON Schema rules, field constraints, and covenant calculation formulas.

## Core Modules & Responsibilities

* **`schemas/risk_report.py`:** Defines `AllowedDemoTicker` (`Literal["FBRK", "CNTS", "NWND"]`), `RiskFactor` (`category`, `severity`, `evidence_quote`, `mitigation_note`), and `EarningsRiskReport` (`company_ticker`, `quarter`, `overall_risk_score` `1–10`, `executive_summary`, `top_risks`, `portfolio_action`).

* **`src/structured_agent.py`:** Tier 1 baseline that registers a versioned `earnings-risk-analyst` agent with strict JSON schema output (`_strict_schema` setting `additionalProperties: false` across root and `$defs` object definitions) for direct filing analysis.

* **`src/tools_rag_agent.py`:** Tier 2 hybrid workflow combining `FileSearchTool` retrieval with deterministic covenant math in `evaluate_credit_covenants`—computing net debt, net leverage ratio, leverage headroom, undrawn revolver capacity, liquidity buffer, liquidity cushion, revolver utilization percentage, clean-down trigger breach (`> 80.0%`), and overall covenant compliance.

* **`src/provision_rag_agent.py`:** Provisions the persistent vector store (`whitelisted-issuers-q3-2026-persistent`), uploads `data/fabrikam_q3_2026_filing.md`, `data/contoso_q3_2026_filing.md`, and `data/northwind_q3_2026_filing.md` with `attributes={"ticker": ticker}`, and registers `earnings-risk-analyst-rag` with per-issuer grounding instructions.

## Cross-Issuer Isolation & Grounding Strategy

Each whitelisted synthetic issuer (`FBRK`, `CNTS`, and `NWND`) has distinct debt levels, EBITDA figures, credit facility limits, liquidity thresholds, and covenant or cure/certification windows. To prevent metrics, risk triggers, or cure windows from one issuer bleeding into another during multi-issuer queries or portfolio comparisons, the pipeline enforces isolation in two places:

* **Vector Store File Metadata:** Each uploaded Q3 2026 filing is tagged with `attributes={"ticker": ticker}` during `openai_client.vector_stores.files.upload_and_poll(...)`.

* **Agent Instructions:** `earnings-risk-analyst-rag` is explicitly instructed to use `file_search` strictly for the requested issuer ticker (`FBRK`, `CNTS`, or `NWND`), never mix figures, triggers, or cure windows across issuers, and invoke `evaluate_credit_covenants` before producing the final structured `EarningsRiskReport`.