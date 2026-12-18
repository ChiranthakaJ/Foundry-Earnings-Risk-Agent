# Foundry Earnings Risk Agent

End-to-end institutional earnings and credit covenant risk assessment solution built with **Microsoft Azure AI Foundry**, **Pydantic v2**, **FastAPI**, **OpenTelemetry / Foundry Evaluators**, and **Microsoft Copilot Studio**.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures in this repository are synthetic demonstration data created for architectural and workflow validation.

---

## Introduction

**Foundry Earnings Risk Agent** evaluates quarterly earnings releases and senior credit facility terms across whitelisted issuers (`FBRK`, `CNTS`, and `NWND`) to produce consistent, schema-validated credit risk reports (`EarningsRiskReport`). It pairs document-grounded retrieval (`file_search`) and deterministic Python covenant calculations (`evaluate_credit_covenants`) with a FastAPI bridge so Power Platform and Copilot Studio (`Portfolio Risk Copilot`) workflows can consume structured risk assessments reliably.

---

## Key Features

* **Whitelisted Issuer Guardrails:** Restricts supported demo tickers via `AllowedDemoTicker` (`Literal["FBRK", "CNTS", "NWND"]`) representing *Fabrikam Industrial Systems*, *Contoso Enterprise Cloud Holdings*, and *Northwind Global Logistics & Cold Chain Corp.*
* **Strict Structured Outputs:** Compiles Pydantic v2 models (`EarningsRiskReport` and `RiskFactor`) into normalized JSON schemas (`additionalProperties: false`) and validates responses before downstream use.
* **Ticker-Tagged RAG Grounding:** Indexes Q3 2026 filings into a persistent Foundry vector store with `ticker` metadata and explicit per-issuer instructions to prevent cross-issuer covenant or cure-window bleed.
* **Deterministic Covenant Calculations:** Computes net debt, net leverage ratio, headroom, liquidity buffer, liquidity cushion, revolver utilization percentage, clean-down trigger status, and covenant compliance in Python (`evaluate_credit_covenants`).
* **FastAPI & Copilot Studio Integration:** Exposes `/health`, `/api/v1/analyze-filing`, and `/api/v1/assess-issuer` endpoints alongside OpenAPI / Custom Connector artifacts in `power-platform/`.
* **Observability & Quality Gates:** Tracks OpenTelemetry spans and inference latency alongside `GroundednessEvaluator`, `RelevanceEvaluator`, and `CoherenceEvaluator` scorecards.

---

## Repository Structure

```text
Foundry-Earnings-Risk-Agent/
├── data/
│   ├── contoso_q3_2026_filing.md
│   ├── fabrikam_q3_2026_filing.md
│   └── northwind_q3_2026_filing.md
├── diagrams/
│   ├── solution-architecture.jpeg
│   ├── ticker-scoped-rag-deterministic-covenant-sequence.jpeg
│   ├── pydantic-output-covenant-model-and-entity-relationship.jpeg
│   ├── fastapi-bridge-and-copilot-studio.jpeg
│   └── evaluation-and-observability.jpeg
├── docs/
│   ├── 01-solution-architecture.md
│   ├── 02-ticker-scoped-rag-deterministic-covenant-sequence.md
│   ├── 03-pydantic-output-covenant-model-and-entity-relationship.md
│   ├── 04-fastapi-bridge-and-copilot-studio.md
│   └── 05-evaluation-and-observability.md
├── error-or-debug-messages-output/
│   └── rag-agent-output.txt
├── power-platform/
│   ├── openapi-custom-connector.json
│   ├── openapi.json
│   ├── power-automate-parse-json-schema.json
│   └── swagger-2.0.json
├── samples/
│   ├── eval_and_trace_output.txt
│   ├── python-files.txt
│   ├── structured_agent_output.txt
│   └── tools_rag_agent_output.txt
├── schemas/
│   └── risk_report.py
├── screenshots/
│   ├── agent-execution-locally/
│   │   ├── Expose the local API via Azure Dev Tunnel (for Copilot Studio and Power Platform).png
│   │   └── Start the FastAPI bridge.png
│   └── final-output-agent-findings/
│       ├── CNTS-Part-01,.png
│       ├── CNTS-Part-02,.png
│       ├── FBRK-Part-01,.png
│       ├── FBRK-Part-02,.png
│       ├── FBRK-Part-03,.png
│       ├── NWND-Part-01,.png
│       ├── NWND-Part-02,.png
│       └── NWND-Part-03,.png
├── src/
│   ├── api_server.py
│   ├── eval_and_trace.py
│   ├── provision_rag_agent.py
│   ├── structured_agent.py
│   └── tools_rag_agent.py
├── .env.example
├── .gitignore
└── README.md
```

---

## Architecture & Workflow Diagrams

1. **[Solution Architecture](diagrams/System%20Architecture.jpeg)**

   ![Solution Architecture](diagrams/System%20Architecture.jpeg)

2. **[Pydantic Output Covenant Model And Entity Relationship](diagrams/Entity%20Relationship%20Diagram.jpeg)**

   ![Pydantic Output Covenant Model And Entity Relationship](diagrams/Entity%20Relationship%20Diagram.jpeg)

3. **[FastAPI  Bridge  And  Copilot  Studio](diagrams/FastAPI%20Bridge%20and%20Copilot%20Studio.jpeg)**

   ![FastAPI  Bridge  And  Copilot  Studio](diagrams/FastAPI%20Bridge%20and%20Copilot%20Studio.jpeg)

4. **[Ticker Scoped RAG Deterministic Covenant Sequence](diagrams/Runtime%20Sequence%20V1.jpeg)**

   ![Ticker Scoped RAG Deterministic Covenant Sequence](diagrams/Runtime%20Sequence%20V1.jpeg)

5. **[Evaluation and Observability](diagrams/Evaluation%20and%20Observability.jpeg)**

   ![Evaluation And Observability](diagrams/Evaluation%20and%20Observability.jpeg)


---

## Architecture & Documentation Deliverables

1. **[Solution Architecture](./docs/01-solution-architecture.md)** — System architecture diagram, core modules, and cross-issuer grounding strategy.
2. **[Ticker-Scoped RAG & Deterministic Covenant Sequence](./docs/02-ticker-scoped-rag-deterministic-covenant-sequence.md)** — Multi-turn retrieval, function-call execution loop, and structured report synthesis flow.
3. **[Pydantic Output & Covenant Entity Relationship](./docs/03-pydantic-output-covenant-model-and-entity-relationship.md)** — Entity-relationship diagram, `EarningsRiskReport` / `RiskFactor` contracts, and deterministic covenant metrics.
4. **[FastAPI Bridge & Copilot Studio Integration](./docs/04-fastapi-bridge-and-copilot-studio.md)** — End-to-end API/tunnel diagram, REST endpoints, Power Platform connector files, and Copilot Studio integration notes.
5. **[Evaluation & OpenTelemetry Observability](./docs/05-evaluation-and-observability.md)** — OpenTelemetry span hierarchy diagram, latency instrumentation, and automated Foundry quality evaluators.

---

## Quick Start (PowerShell)

1. **Activate the virtual environment and configure `.env`:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   Set `AZURE_AI_PROJECT_ENDPOINT`, `AZURE_AI_MODEL_DEPLOYMENT_NAME` (such as `gpt-5-mini`), and optionally `FOUNDRY_AGENT_NAME` in `.env`.

2. **Provision the persistent vector store and RAG agent:**
   ```powershell
   python -m src.provision_rag_agent
   ```

3. **Start the FastAPI bridge:**
   ```powershell
   uvicorn src.api_server:app --host 0.0.0.0 --port 8000 --reload
   ```

4. **Expose the local API via Azure Dev Tunnel (for Copilot Studio / Power Platform):**
   ```powershell
   devtunnel host foundry-rag-bridge
   ```

5. **Run OpenTelemetry tracing and quality evaluation:**
   ```powershell
   python -m src.eval_and_trace
   ```

---

## Execution & Output Screenshots

### Local Runtime & Tunnel Execution (`./screenshots/agent-execution-locally/`)
* **[Start the FastAPI Bridge (`uvicorn` on port `8000`)](<./screenshots/agent-execution-locally/Start the FastAPI bridge.png>)**
* **[Expose the Local API via Azure Dev Tunnel (`devtunnel host foundry-rag-bridge`)](<./screenshots/agent-execution-locally/Expose the local API via Azure Dev Tunnel (for Copilot Studio and Power Platform).png>)**

### Copilot Studio Sample Output Findings (`./screenshots/final-output-agent-findings/`)
All 8 screenshots are clean of sensitive tenant/subscription identifiers and demonstrate multi-issuer covenant assessments across `FBRK`, `CNTS`, and `NWND`:

#### Fabrikam Industrial Systems (`FBRK`)
* **[Metrics & Covenant Tests (`FBRK-Part-01,.png`)](./screenshots/final-output-agent-findings/FBRK-Part-01,.png)**
* **[Step-Down Analysis & Top Risks (`FBRK-Part-02,.png`)](./screenshots/final-output-agent-findings/FBRK-Part-02,.png)**
* **[Escalation Recommendation (`FBRK-Part-03,.png`)](./screenshots/final-output-agent-findings/FBRK-Part-03,.png)**

#### Contoso Enterprise Cloud Holdings (`CNTS`)
* **[Metrics & Covenant Tests (`CNTS-Part-01,.png`)](./screenshots/final-output-agent-findings/CNTS-Part-01,.png)**
* **[Top Risks & FBRK Comparison (`CNTS-Part-02,.png`)](./screenshots/final-output-agent-findings/CNTS-Part-02,.png)**

#### Northwind Global Logistics & Cold Chain Corp. (`NWND`)
* **[Metrics, Covenant Tests & Cure Math (`NWND-Part-01.png`)](./screenshots/final-output-agent-findings/NWND-Part-01.png)**
* **[Top Risks & Escalation Steps (`NWND-Part-02.png`)](./screenshots/final-output-agent-findings/NWND-Part-02.png)**
* **[Cross-Issuer Portfolio Comparison (`NWND` vs. `FBRK` vs. `CNTS` — `NWND-Part-03.png`)](./screenshots/final-output-agent-findings/NWND-Part-03.png)**

---

## Sample Outputs & Trace Artifacts (`./samples/`)

* **[OpenTelemetry Trace & Evaluation Scorecard (`eval_and_trace_output.txt`)](./samples/eval_and_trace_output.txt)** — Captured span hierarchy (`tool.evaluate_credit_covenants`, `foundry.agent_inference`, `schema.validate_risk_report`, `foundry.quality_evaluation`) and `5.0` quality evaluation scores (`groundedness`, `relevance`, `coherence`) for `FBRK`.
* **[Tier 1 Structured Extraction Output (`structured_agent_output.txt`)](./samples/structured_agent_output.txt)** — Schema-validated `EarningsRiskReport` JSON generated by `earnings-risk-analyst` for `FBRK`.
* **[Tier 2 RAG + Covenant Tool Output (`tools_rag_agent_output.txt`)](./samples/tools_rag_agent_output.txt)** — Deterministic `evaluate_credit_covenants` calculation trace paired with the validated `EarningsRiskReport` JSON from `earnings-risk-analyst-rag`.
* **[Python Module Manifest (`python-files.txt`)](./samples/python-files.txt)** — Inventory of Python modules across `schemas/` and `src/`.

---

## Troubleshooting & Debug Logs (`./error-or-debug-messages-output/`)

* **[Windows Console UTF-8 Encoding Capture (`rag-agent-output.txt`)](./error-or-debug-messages-output/rag-agent-output.txt)** — PowerShell `Tee-Object` output demonstrating a `cp1252` `UnicodeEncodeError` when printing Unicode symbols (`≥`) to the Windows console; run `$env:PYTHONUTF8=1` in PowerShell before executing scripts to force UTF-8 stdout encoding.
