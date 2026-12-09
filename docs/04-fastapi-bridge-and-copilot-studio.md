# FastAPI Bridge & Copilot Studio Integration

## Introduction

This document covers how `src/api_server.py` exposes the Foundry agents over HTTP and how Power Platform components—including Custom Connectors, Power Automate flows, and Copilot Studio (`Portfolio Risk Copilot`)—invoke risk assessments and receive validated `EarningsRiskReport` payloads.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures are synthetic demonstration data created for architectural and workflow validation.

## End-to-End Request & Tunnel Flow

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
  },
  'flowchart': {
    'nodeSpacing': 36,
    'rankSpacing': 52,
    'padding': 16
  }
}}%%
flowchart LR
    subgraph PowerPlatform["Power Platform"]
        COPILOT["Copilot Studio<br/>Portfolio Risk Copilot"]
        CONN["Custom Connector<br/>OpenAPI Contract"]
    end

    subgraph Tunnel["Dev Tunnel"]
        DT["Azure Dev Tunnel<br/>(devtunnel host)"]
    end

    subgraph FastAPI["FastAPI Bridge"]
        H["GET&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br/>/health"]
        AF["POST /api/v1/<br/>analyze-filing"]
        AI["POST /api/v1/<br/>assess-issuer"]
        LOOP["Function-Call Loop<br/>evaluate_credit_covenants"]
    end

    subgraph FoundrySvc["AI Foundry"]
        RAG["earnings-risk-<br/>analyst-rag"]
        DIRECT["earnings-risk-<br/>analyst"]
    end

    COPILOT --> CONN --> DT
    DT --> H
    DT --> AF --> DIRECT
    DT --> AI --> RAG
    RAG <--> LOOP
```

## Endpoints, Connector Artifacts & Hosting Notes

### REST Endpoints (`src/api_server.py`)

* **`GET /health`:** Lightweight health check returning service status, registered agent names, and `"EarningsRiskReport"` schema metadata.

* **`POST /api/v1/analyze-filing`:** Accepts `FilingAnalysisRequest` (`company_ticker`, `quarter`, and `filing_text` with `min_length=20`), invokes `earnings-risk-analyst`, and returns a validated `EarningsRiskReport`.

* **`POST /api/v1/assess-issuer`:** Accepts `IssuerAssessmentRequest` (`company_ticker`, `quarter` defaulting to `"Q3 2026"`, and `user_query`), creates a Foundry conversation, invokes `agent_name` (`FOUNDRY_AGENT_NAME`, defaulting to `"earnings-risk-analyst-rag"`), loops over any `evaluate_credit_covenants` function calls, and returns a validated `EarningsRiskReport`.

* **Error Handling:** Downstream Foundry or validation exceptions are raised as HTTP `502` responses (`Foundry agent invocation failed: ...`).

### Power Platform & Dev Tunnel Setup

* **Connector & Schema Files (`power-platform/`):** Includes `openapi-custom-connector.json`, `openapi.json`, `power-automate-parse-json-schema.json`, and `swagger-2.0.json` for Custom Connector registration and flow payload parsing.

* **Local Tunneling:** Run Uvicorn locally (for example on port `8000`) and expose it via `devtunnel host` when testing Copilot Studio or Power Automate against a local machine, authenticating to Azure AI Foundry via `DefaultAzureCredential`.