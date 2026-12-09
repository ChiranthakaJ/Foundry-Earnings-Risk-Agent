# Evaluation & OpenTelemetry Observability

## Introduction

This document describes how `src/eval_and_trace.py` instruments execution spans, measures inference latency, and runs automated quality evaluations (`GroundednessEvaluator`, `RelevanceEvaluator`, and `CoherenceEvaluator`) using Entra ID authentication (`DefaultAzureCredential`) without static API keys.

> **Disclaimer:** All company names, ticker symbols (`FBRK`, `CNTS`, `NWND`), filings, and financial figures are synthetic demonstration data created for architectural and workflow validation.

---

## OpenTelemetry Span Hierarchy & Quality Gate Flow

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
flowchart TD
    ROOT["Span: earnings_risk_pipeline\n(entity.ticker, agent.name)"]
    S1["Child Span: tool.evaluate_credit_covenants\n(covenant.compliant, net_leverage, liquidity_buffer_m)"]
    S2["Child Span: foundry.agent_inference\n(gen_ai.response.latency_ms)"]
    S3["Child Span: schema.validate_risk_report\n(report.risk_score, report.portfolio_action)"]
    S4["Child Span: foundry.quality_evaluation\n(Groundedness, Relevance, Coherence)"]
    OUT["JSON Evaluation Scorecard\n(stdout / CI Artifact)"]

    ROOT --> S1 --> S2 --> S3 --> S4 --> OUT
```

---

## Instrumentation & Evaluator Details (`src/eval_and_trace.py`)

* **Tracer Configuration (`_configure_tracer`):** Creates an OpenTelemetry `Resource` (`service.name: "foundry-earnings-risk-agent"`, `service.version: "3.0.0"`) with a `TracerProvider` and `BatchSpanProcessor(ConsoleSpanExporter())` (swappable or extendable for Azure Monitor / Application Insights).
* **Traced Pipeline Stages (`run_eval_and_trace`):**
  1. `tool.evaluate_credit_covenants`: Runs deterministic covenant math for `FBRK` and records `covenant.compliant`, `covenant.net_leverage`, and `covenant.liquidity_buffer_m`.
  2. `foundry.agent_inference`: Calls `earnings-risk-analyst` with the query, covenant output, and `data/fabrikam_q3_2026_filing.md`, recording `gen_ai.response.latency_ms`.
  3. `schema.validate_risk_report`: Validates the response JSON with `EarningsRiskReport.model_validate_json(...)` and records `report.risk_score` and `report.portfolio_action`.
  4. `foundry.quality_evaluation`: Derives the judge endpoint via `_build_judge_model_config()`, initializes `GroundednessEvaluator`, `RelevanceEvaluator`, and `CoherenceEvaluator` with `is_reasoning_model=True` and `DefaultAzureCredential()`, records `eval.groundedness`, and prints a JSON scorecard.