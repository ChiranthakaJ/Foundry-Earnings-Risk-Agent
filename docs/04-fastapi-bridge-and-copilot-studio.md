# FastAPI Bridge & Copilot Studio Integration

## Introduction

This document covers how `src/api_server.py` exposes the Foundry agents over HTTP and how Power Platform components—including Custom Connectors, Power Automate flows, and Copilot Studio (`Portfolio Risk Copilot`)—invoke risk assessments and receive validated `EarningsRiskReport` payloads.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures are synthetic demonstration data created for architectural and workflow validation.

## End-to-End Request & Tunnel Flow

```mermaid
flowchart LR
    subgraph PowerPlatform["Microsoft Power Platform"]
        COPILOT["Copilot Studio\nPortfolio Risk Copilot"]
        CONN["Custom Connector /\nOpenAPI Contract"]
    end

    subgraph Tunnel["Local / Dev Exposure"]
        DT["Azure Dev Tunnel\n(devtunnel host)"]
    end

    subgraph FastAPI["FastAPI Bridge (src/api_server.py)"]
        H["GET /health"]
        AF["POST /api/v1/analyze-filing"]
        AI["POST /api/v1/assess-issuer"]
        LOOP["Function-Call Loop\nevaluate_credit_covenants"]
    end

    subgraph FoundrySvc["Azure AI Foundry"]
        RAG["earnings-risk-analyst-rag"]
        DIRECT["earnings-risk-analyst"]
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