# Ticker-Scoped RAG & Deterministic Covenant Sequence

## Introduction

This document explains the multi-turn execution sequence used when evaluating an issuer's Q3 2026 earnings release and senior credit facility covenants through `earnings-risk-analyst-rag`. Rather than letting the model compute credit ratios or mix metrics across companies, the workflow pairs ticker-tagged vector store retrieval (`FileSearchTool`) with deterministic Python calculations (`evaluate_credit_covenants`) before validating the final `EarningsRiskReport` payload.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures are synthetic demonstration data created for architectural and workflow validation.

---

## Runtime Sequence Diagram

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
sequenceDiagram
    autonumber
    participant Caller as Caller / API Bridge
    participant Foundry as Foundry Agent (earnings-risk-analyst-rag)
    participant VS as Vector Store (ticker metadata)
    participant Math as evaluate_credit_covenants()

    Caller->>Foundry: Request assessment for ticker (FBRK / CNTS / NWND) & quarter
    Foundry->>VS: file_search filtered to matching issuer ticker
    VS-->>Foundry: Return issuer filing & credit facility terms
    Foundry->>Caller: Emit function_call (debt, cash, EBITDA, revolver, limits)
    Caller->>Math: Run deterministic Python calculation
    Math-->>Caller: Return leverage, liquidity buffer, utilization, compliance
    Caller->>Foundry: Submit function_call_output
    Foundry-->>Caller: Return JSON matching EarningsRiskReport schema
```

---

## Step-by-Step Execution Flow

1. **Session & Prompt Creation:** The caller (`src/api_server.py` or `src/tools_rag_agent.py`) opens a Foundry conversation (`openai_client.conversations.create()`) and sends a ticker-scoped assessment prompt (`FBRK`, `CNTS`, or `NWND`) for the target quarter.
2. **Issuer-Grounded Document Retrieval:** `earnings-risk-analyst-rag` uses `FileSearchTool` over the persistent vector store (`whitelisted-issuers-q3-2026-persistent`) to pull balance sheet figures, credit facility commitments, and covenant terms for the requested issuer without bleeding terms from other tickers.
3. **Deterministic Tool Request:** The agent emits a `function_call` for `evaluate_credit_covenants` passing the extracted numeric inputs (`total_debt_millions`, `cash_millions`, `ttm_ebitda_millions`, `revolver_drawn_millions`, `revolver_limit_millions`, `max_net_leverage`, and `min_liquidity_millions`).
4. **Local Python Execution & Loop Continuation:** The caller parses `call.arguments`, runs `evaluate_credit_covenants(**args)` in Python, and sends the JSON result back as a `function_call_output` tied to `call.call_id` until no further `function_call` items remain.
5. **Schema-Validated Output:** Once synthesis finishes, the caller parses and validates `response.output_text` against `EarningsRiskReport` via `EarningsRiskReport.model_validate_json(...)`.