"""
Phase 4 (Pattern B): Enterprise REST Bridge for Power Automate, Custom Connectors & Dataverse.

Exposes the Microsoft Foundry `earnings-risk-analyst` and `earnings-risk-analyst-rag` agents
over a strongly typed FastAPI HTTP endpoint so Power Automate flows, Copilot Studio REST Tools /
Custom Connectors, and Azure Logic Apps can trigger structured earnings risk assessments and ingest
deterministic `EarningsRiskReport` payloads directly into Microsoft Dataverse.

Disclaimer: All company names, tickers, and financial figures are fictional demo data.
"""

# Import json to parse function-call argument strings returned by the model.
import json

# Import os to read environment variables and runtime configuration settings.
import os

# Import load_dotenv to load local environment variables from .env into os.environ.
from dotenv import load_dotenv

# Import FastAPI and HTTPException to build the REST API and return clean 502 error responses.
from fastapi import FastAPI, HTTPException

# Import BaseModel and Field from Pydantic to define and validate request payloads.
from pydantic import BaseModel, Field

# Import DefaultAzureCredential to authenticate against Azure AI Foundry using Entra ID / CLI / managed identity.
from azure.identity import DefaultAzureCredential

# Import AIProjectClient to connect to the Azure AI Foundry project and get an OpenAI-compatible client.
from azure.ai.projects import AIProjectClient

# Import the whitelisted ticker type and validated response schema from our domain contract module.
from schemas.risk_report import AllowedDemoTicker, EarningsRiskReport

# Import the deterministic credit covenant calculator used during RAG agent tool calls.
from src.tools_rag_agent import evaluate_credit_covenants

# Load variables from .env before initializing the FastAPI app or reading env vars.
load_dotenv()

# Instantiate the FastAPI application with metadata used for OpenAPI / Custom Connector generation.
app = FastAPI(
    title="Foundry Institutional Earnings Risk API",
    description=(
        "Enterprise integration bridge connecting Microsoft Foundry's versioned "
        "`earnings-risk-analyst` and `earnings-risk-analyst-rag` agents with Copilot Studio, "
        "Power Automate, Custom Connectors, and Dataverse."
    ),
    version="1.0.0",
)


class FilingAnalysisRequest(BaseModel):
    """Inbound payload sent by Power Automate or an enterprise document ingestion trigger."""

    # Restrict incoming tickers to the approved demo set (FBRK, CNTS, or NWND).
    company_ticker: AllowedDemoTicker = Field(
        ..., description="Whitelisted demo ticker symbol (FBRK, CNTS, or NWND)."
    )

    # Capture the target fiscal quarter for the submitted filing text.
    quarter: str = Field(..., example="Q3 2026", description="Reporting fiscal quarter.")

    # Require at least 20 characters so empty or near-blank filing payloads are rejected early.
    filing_text: str = Field(
        ...,
        min_length=20,
        description="Raw earnings release text or extracted SharePoint filing content.",
    )


class IssuerAssessmentRequest(BaseModel):
    """Conversational request sent by Copilot Studio when querying the RAG-backed Foundry agent."""

    # Restrict requests to whitelisted demo tickers before invoking the RAG agent.
    company_ticker: AllowedDemoTicker = Field(
        ..., description="Whitelisted demo ticker symbol (FBRK, CNTS, or NWND)."
    )

    # Default to "Q3 2026" when the caller does not specify a reporting quarter.
    quarter: str = Field(default="Q3 2026", description="Reporting fiscal quarter.")

    # Natural-language prompt from Copilot Studio describing the requested risk assessment.
    user_query: str = Field(
        ...,
        description="Natural-language earnings and credit covenant assessment request.",
    )


@app.get("/health", tags=["Operations"])
def health_check() -> dict:
    """Liveness probe for Azure Container Apps, App Service, or Power Platform Custom Connectors."""
    # Return a lightweight status payload so hosting platforms and connectors can verify availability.
    return {
        "status": "healthy",
        "agents": ["earnings-risk-analyst", "earnings-risk-analyst-rag"],
        "schema": "EarningsRiskReport",
    }


@app.post(
    "/api/v1/analyze-filing",
    response_model=EarningsRiskReport,
    operation_id="AnalyzeEarningsFiling",
    tags=["Risk Analysis"],
    summary="Analyze an earnings filing via Microsoft Foundry and return a structured risk report",
)
def analyze_filing(request: FilingAnalysisRequest) -> EarningsRiskReport:
    """
    Forwards an inbound filing payload to the registered Microsoft Foundry agent and returns
    a Pydantic-validated `EarningsRiskReport` ready for Dataverse row creation and Teams alerts.
    """
    try:
        # Open managed Azure credential, Foundry project client, and OpenAI client contexts.
        with (
            DefaultAzureCredential() as credential,
            AIProjectClient(
                endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
                credential=credential,
            ) as project_client,
            project_client.get_openai_client() as openai_client,
        ):
            # Build a direct analysis prompt containing the ticker, quarter, and raw filing text.
            prompt = (
                f"Analyze this {request.quarter} filing for {request.company_ticker} "
                f"and return a structured risk report:\n\n{request.filing_text}"
            )

            # Call the Foundry Responses API and route execution to the `earnings-risk-analyst` agent.
            response = openai_client.responses.create(
                input=prompt,
                extra_body={
                    "agent_reference": {
                        "name": "earnings-risk-analyst",
                        "type": "agent_reference",
                    }
                },
            )

            # Parse and validate the JSON output against `EarningsRiskReport` before returning.
            return EarningsRiskReport.model_validate_json(response.output_text)
    except Exception as exc:
        # Surface downstream Foundry or validation errors as a clean HTTP 502 Bad Gateway response.
        raise HTTPException(status_code=502, detail=f"Foundry agent invocation failed: {exc}") from exc


@app.post(
    "/api/v1/assess-issuer",
    response_model=EarningsRiskReport,
    operation_id="AssessIssuerRisk",
    tags=["Risk Analysis"],
    summary="Run a RAG-grounded earnings and covenant risk assessment for a whitelisted issuer",
)
def assess_issuer(request: IssuerAssessmentRequest) -> EarningsRiskReport:
    """
    Invokes the RAG-enabled Foundry agent (`earnings-risk-analyst-rag`) using its indexed
    earnings releases and credit agreements, returning a structured `EarningsRiskReport`.
    """
    try:
        # Allow overriding the target Foundry agent via env var while defaulting to the RAG agent.
        agent_name = os.getenv("FOUNDRY_AGENT_NAME", "earnings-risk-analyst-rag")

        # Initialize Azure authentication and Foundry/OpenAI clients for this assessment request.
        with (
            DefaultAzureCredential() as credential,
            AIProjectClient(
                endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
                credential=credential,
            ) as project_client,
            project_client.get_openai_client() as openai_client,
        ):
            # Create a conversation thread so multi-step tool calls stay linked in one session.
            conversation = openai_client.conversations.create()

            # Instruct the agent to ground numbers in indexed filings, call the covenant tool, and return structured JSON.
            prompt = (
                f"[{request.company_ticker} | {request.quarter}] {request.user_query}\n"
                "Ground all figures in the indexed earnings release and credit facility documents, "
                "call evaluate_credit_covenants to compute deterministic ratios, and return a structured EarningsRiskReport."
            )

            # Send the initial request to the RAG agent inside the new conversation.
            response = openai_client.responses.create(
                conversation=conversation.id,
                input=prompt,
                extra_body={
                    "agent_reference": {
                        "name": agent_name,
                        "type": "agent_reference",
                    }
                },
            )

            # Loop while the model requests function tool calls until it produces the final answer.
            while True:
                # Filter model output items for any `function_call` requests.
                tool_calls = [item for item in response.output if item.type == "function_call"]

                # Exit the loop once no further tool calls are requested.
                if not tool_calls:
                    break

                # Collect tool outputs to send back to the model for the next reasoning step.
                tool_outputs = []
                for call in tool_calls:
                    # Deserialize JSON arguments passed by the model for `evaluate_credit_covenants`.
                    args = json.loads(call.arguments)

                    # Execute the deterministic covenant calculation in Python.
                    output = evaluate_credit_covenants(**args)

                    # Append the formatted function call output matched to `call.call_id`.
                    tool_outputs.append(
                        {
                            "type": "function_call_output",
                            "call_id": call.call_id,
                            "output": output,
                        }
                    )

                # Submit tool results back into the same conversation so the agent can finalize the report.
                response = openai_client.responses.create(
                    conversation=conversation.id,
                    input=tool_outputs,
                    extra_body={
                        "agent_reference": {
                            "name": agent_name,
                            "type": "agent_reference",
                        }
                    },
                )

            # Validate the final JSON payload against `EarningsRiskReport` and return it.
            return EarningsRiskReport.model_validate_json(response.output_text)
    except Exception as exc:
        # Wrap any SDK, tool execution, or schema validation failure in an HTTP 502 error.
        raise HTTPException(status_code=502, detail=f"Foundry agent invocation failed: {exc}") from exc
