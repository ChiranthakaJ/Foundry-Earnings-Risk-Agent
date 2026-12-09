"""
Tier 3: Automated Quality Evaluation & OpenTelemetry Observability.

Demonstrates production AI governance and operational readiness for Microsoft Foundry agents:
1. Instruments agent execution, tool invocation, and Pydantic schema validation with
   OpenTelemetry (`opentelemetry-sdk`) spans and latency attributes.
2. Evaluates the grounded `EarningsRiskReport` deliverable against `data/fabrikam_q3_2026_filing.md`
   using Foundry's `azure-ai-evaluation` (`GroundednessEvaluator`, `RelevanceEvaluator`,
   and `CoherenceEvaluator`) authenticated via Entra ID (`DefaultAzureCredential`).
3. Emits a reproducible JSON evaluation scorecard ready for CI/CD quality gates and GitHub artifacts.

Disclaimer: All company names, tickers, and financial figures are fictional demo data.
"""

# Import json to parse tool JSON strings and print the formatted evaluation scorecard.
import json

# Import os to read environment variables like project endpoint and model deployment name.
import os

# Import time for high-resolution latency measurement around agent inference.
import time

# Import Path to read the sample Q3 2026 filing file cleanly across platforms.
from pathlib import Path

# Import load_dotenv to populate environment variables from the local .env file.
from dotenv import load_dotenv

# Import DefaultAzureCredential for passwordless Entra ID / Azure CLI / managed identity auth.
from azure.identity import DefaultAzureCredential

# Import AIProjectClient to connect to the Azure AI Foundry project and get an OpenAI client.
from azure.ai.projects import AIProjectClient

# Import Foundry evaluation config and built-in quality evaluators.
from azure.ai.evaluation import (
    AzureOpenAIModelConfiguration,
    CoherenceEvaluator,
    GroundednessEvaluator,
    RelevanceEvaluator,
)

# Import OpenTelemetry trace API for creating spans and attributes.
from opentelemetry import trace

# Import Resource to attach service name and version metadata to emitted traces.
from opentelemetry.sdk.resources import Resource

# Import TracerProvider and batch/console exporters for span lifecycle management.
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

# Import the Pydantic output contract and deterministic covenant tool from our project modules.
from schemas.risk_report import EarningsRiskReport
from src.tools_rag_agent import evaluate_credit_covenants

# Load environment variables from .env before reading config values.
load_dotenv()

# Point to Fabrikam's Q3 2026 filing used as grounding context for evaluation.
FILING_PATH = Path("data/fabrikam_q3_2026_filing.md")


def _configure_tracer() -> trace.Tracer:
    """
    Configures an OpenTelemetry TracerProvider with service metadata.

    In local/CI runs, spans export cleanly to stdout (and can be routed to Azure Monitor /
    Application Insights in Foundry by attaching `AzureMonitorTraceExporter`).
    """
    # Tag all spans with the service name and version for trace filtering and grouping.
    resource = Resource.create({"service.name": "foundry-earnings-risk-agent", "service.version": "3.0.0"})

    # Create the tracer provider and attach a batched console span exporter.
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

    # Register the provider globally and return a tracer scoped to this module.
    trace.set_tracer_provider(provider)
    return trace.get_tracer(__name__)


def _build_judge_model_config() -> AzureOpenAIModelConfiguration:
    """
    Derives the Azure OpenAI judge model endpoint from `AZURE_AI_PROJECT_ENDPOINT`
    so `azure-ai-evaluation` authenticates via `DefaultAzureCredential` with zero API keys.
    """
    # Strip trailing slashes so endpoint splitting and replacement stay predictable.
    project_endpoint = os.environ["AZURE_AI_PROJECT_ENDPOINT"].rstrip("/")

    # Convert https://<resource>.services.ai.azure.com/api/projects/<project>
    # to the underlying Cognitive Services / Azure OpenAI base endpoint.
    azure_endpoint = project_endpoint.split("/api/projects/")[0].replace(
        ".services.ai.azure.com", ".cognitiveservices.azure.com"
    )

    # Return the judge model configuration pointing to the deployed model in this resource.
    return AzureOpenAIModelConfiguration(
        azure_endpoint=azure_endpoint,
        azure_deployment=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
        api_version="2024-12-01-preview",
    )


def run_eval_and_trace() -> None:
    """Executes a traced risk analysis run and scores output quality with Foundry evaluators."""
    # Initialize tracing and load the Fabrikam filing text plus evaluation prompt.
    tracer = _configure_tracer()
    filing_context = FILING_PATH.read_text(encoding="utf-8")
    query = (
        "Assess Q3 2026 credit covenants, liquidity buffer, FX exposure, and operational risks "
        "for Fabrikam Industrial Systems (FBRK)."
    )

    # Open the top-level span covering the full evaluation and tracing pipeline.
    with tracer.start_as_current_span("earnings_risk_pipeline") as root_span:
        root_span.set_attribute("entity.ticker", "FBRK")
        root_span.set_attribute("agent.name", "earnings-risk-analyst-rag")

        # Span 1: Deterministic Python covenant verification.
        with tracer.start_as_current_span("tool.evaluate_credit_covenants") as tool_span:
            # Run deterministic covenant math with Fabrikam's Q3 2026 debt, cash, EBITDA, and revolver numbers.
            covenant_json = evaluate_credit_covenants(
                total_debt_millions=1480.0,
                cash_millions=115.0,
                ttm_ebitda_millions=475.0,
                revolver_drawn_millions=205.0,
                revolver_limit_millions=250.0,
            )

            # Parse tool output JSON and attach key covenant metrics as trace attributes.
            covenant_metrics = json.loads(covenant_json)
            tool_span.set_attribute("covenant.compliant", covenant_metrics["covenant_compliant"])
            tool_span.set_attribute("covenant.net_leverage", covenant_metrics["net_leverage_ratio"])
            tool_span.set_attribute("covenant.liquidity_buffer_m", covenant_metrics["liquidity_buffer_millions"])

        # Span 2: Invoke registered Foundry agent (`earnings-risk-analyst`) with grounded filing context.
        start_time = time.perf_counter()
        with (
            tracer.start_as_current_span("foundry.agent_inference") as llm_span,
            DefaultAzureCredential() as credential,
            AIProjectClient(
                endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
                credential=credential,
            ) as project_client,
            project_client.get_openai_client() as openai_client,
        ):
            # Send the query, computed covenant numbers, and source filing to the Foundry agent.
            response = openai_client.responses.create(
                input=(
                    f"{query}\n\n"
                    f"Verified Covenant Calculation:\n{covenant_json}\n\n"
                    f"Source Filing:\n{filing_context}"
                ),
                extra_body={"agent_reference": {"name": "earnings-risk-analyst", "type": "agent_reference"}},
            )

            # Record end-to-end model call latency in milliseconds on the inference span.
            latency_ms = round((time.perf_counter() - start_time) * 1000, 1)
            llm_span.set_attribute("gen_ai.response.latency_ms", latency_ms)

        # Span 3: Validate strict Pydantic domain contract.
        with tracer.start_as_current_span("schema.validate_risk_report") as val_span:
            # Parse and validate the raw JSON output into an `EarningsRiskReport` instance.
            report = EarningsRiskReport.model_validate_json(response.output_text)

            # Attach validated report fields to the schema validation span.
            val_span.set_attribute("report.risk_score", report.overall_risk_score)
            val_span.set_attribute("report.portfolio_action", report.portfolio_action)

        # Span 4: Run automated Foundry Quality Evaluators (Groundedness, Relevance, Coherence).
        with tracer.start_as_current_span("foundry.quality_evaluation") as eval_span:
            # Build judge model config and credential for running Foundry evaluators.
            judge_config = _build_judge_model_config()
            credential = DefaultAzureCredential()

            # `is_reasoning_model=True` instructs azure-ai-evaluation to send `max_completion_tokens`
            # instead of legacy `max_tokens` when using gpt-5-mini as the LLM judge.
            groundedness_eval = GroundednessEvaluator(
                model_config=judge_config, credential=credential, is_reasoning_model=True
            )
            relevance_eval = RelevanceEvaluator(
                model_config=judge_config, credential=credential, is_reasoning_model=True
            )
            coherence_eval = CoherenceEvaluator(
                model_config=judge_config, credential=credential, is_reasoning_model=True
            )

            # Serialize the validated report to JSON string for evaluator scoring.
            response_text = report.model_dump_json()

            # Score groundedness against the source filing, plus relevance and coherence on the response.
            groundedness = groundedness_eval(query=query, context=filing_context, response=response_text)
            relevance = relevance_eval(query=query, response=response_text)
            coherence = coherence_eval(query=query, response=response_text)

            # Assemble a structured scorecard combining runtime metrics and evaluator scores.
            scorecard = {
                "entity_ticker": report.company_ticker,
                "inference_latency_ms": latency_ms,
                "covenant_compliant": covenant_metrics["covenant_compliant"],
                "portfolio_action": report.portfolio_action,
                "metrics": {
                    "groundedness": groundedness.get("groundedness"),
                    "groundedness_result": groundedness.get("groundedness_result"),
                    "relevance": relevance.get("relevance"),
                    "relevance_result": relevance.get("relevance_result"),
                    "coherence": coherence.get("coherence"),
                    "coherence_result": coherence.get("coherence_result"),
                },
            }

            # Store the groundedness score on the evaluation span (defaulting to 0 if None).
            eval_span.set_attribute("eval.groundedness", scorecard["metrics"]["groundedness"] or 0)

    # Print the final JSON scorecard to stdout for inspection or CI artifact capture.
    print("\n=== OpenTelemetry Trace & Foundry Evaluation Scorecard ===")
    print(json.dumps(scorecard, indent=2))


# Run the evaluation and tracing workflow when executed directly as a script.
if __name__ == "__main__":
    run_eval_and_trace()
