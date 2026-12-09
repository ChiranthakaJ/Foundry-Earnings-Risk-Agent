# Import os to access environment variables such as the Azure AI Foundry endpoint and model deployment.
import os

# Import Path to build cross-platform file paths for the synthetic Q3 2026 filings.
from pathlib import Path

# Import load_dotenv to load local environment settings from .env into the process environment.
from dotenv import load_dotenv

# Import DefaultAzureCredential for Entra ID / Azure CLI / managed identity authentication without API keys.
from azure.identity import DefaultAzureCredential

# Import AIProjectClient to connect to the Azure AI Foundry project and get an OpenAI client.
from azure.ai.projects import AIProjectClient

# Import model definitions for file search, function tools, prompt agent setup, reasoning, and structured output.
from azure.ai.projects.models import (
    FileSearchTool,
    FunctionTool,
    PromptAgentDefinition,
    PromptAgentDefinitionTextOptions,
    Reasoning,
)

# Import the Pydantic output schema and strict JSON schema helper used to enforce response structure.
from schemas.risk_report import EarningsRiskReport
from src.tools_rag_agent import _strict_schema

# Load environment variables from .env before initializing Foundry clients.
load_dotenv()

# Map each whitelisted issuer ticker to its Q3 2026 filing so files can be tagged
# with ticker metadata during vector store upload and filtered per issuer.
filing_entries = [
    ("FBRK", Path("data/fabrikam_q3_2026_filing.md")),
    ("CNTS", Path("data/contoso_q3_2026_filing.md")),
    ("NWND", Path("data/northwind_q3_2026_filing.md")),
]

# Open managed resource contexts for Azure credentials, the Foundry project client, and the OpenAI client.
with (
    DefaultAzureCredential() as credential,
    AIProjectClient(
        endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
        credential=credential,
    ) as project_client,
    project_client.get_openai_client() as openai_client,
):
    # Create a shared vector store holding all three whitelisted Q3 2026 filings.
    vector_store = openai_client.vector_stores.create(
        name="whitelisted-issuers-q3-2026-persistent"
    )

    # Upload and poll each filing with a `ticker` attribute so each document carries
    # explicit issuer metadata for grounded retrieval.
    for ticker, filing_path in filing_entries:
        # Open each markdown filing in binary read mode for upload to the vector store.
        with filing_path.open("rb") as f:
            openai_client.vector_stores.files.upload_and_poll(
                vector_store_id=vector_store.id,
                file=f,
                attributes={"ticker": ticker},
            )

    # Define the function tool schema so the agent can call deterministic covenant math in Python.
    covenant_tool = FunctionTool(
        name="evaluate_credit_covenants",
        description=(
            "Calculate exact Net Leverage Ratio, Liquidity Buffer, and Revolver Utilization "
            "against senior credit facility maintenance covenants."
        ),
        parameters={
            "type": "object",
            "properties": {
                "total_debt_millions": {"type": "number"},
                "cash_millions": {"type": "number"},
                "ttm_ebitda_millions": {"type": "number"},
                "revolver_drawn_millions": {"type": "number"},
                "revolver_limit_millions": {"type": "number"},
                "max_net_leverage": {"type": "number"},
                "min_liquidity_millions": {"type": "number"},
            },
            # Require all numeric covenant inputs so calculations never run with missing parameters.
            "required": [
                "total_debt_millions",
                "cash_millions",
                "ttm_ebitda_millions",
                "revolver_drawn_millions",
                "revolver_limit_millions",
                "max_net_leverage",
                "min_liquidity_millions",
            ],
            # Disallow extra undeclared properties to keep strict tool calling predictable.
            "additionalProperties": False,
        },
        strict=True,
    )

    # Register a new immutable version of `earnings-risk-analyst-rag` in Microsoft Foundry.
    agent = project_client.agents.create_version(
        agent_name="earnings-risk-analyst-rag",
        definition=PromptAgentDefinition(
            model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
            # Enforce strict per-issuer grounding so covenants, triggers, and cure windows
            # from one ticker (such as NWND's 10-day window) never bleed into another.
            instructions=(
                "You are an institutional capital markets risk analyst. "
                "Use file_search to retrieve exact balance sheet figures and maintenance covenants "
                "strictly for the requested issuer ticker (FBRK, CNTS, or NWND). "
                "Never mix figures, triggers, or cure windows from another issuer. "
                "Then invoke evaluate_credit_covenants to compute deterministic ratios "
                "before generating the final structured report."
            ),
            # Attach both vector-store RAG search and deterministic covenant calculation tools.
            tools=[
                FileSearchTool(vector_store_ids=[vector_store.id]),
                covenant_tool,
            ],
            # Keep reasoning effort low for fast, consistent response latency across runs.
            reasoning=Reasoning(effort="low"),
            # Enforce the `EarningsRiskReport` JSON schema strictly on the final output.
            text=PromptAgentDefinitionTextOptions(
                format={
                    "type": "json_schema",
                    "name": "EarningsRiskReport",
                    "schema": _strict_schema(EarningsRiskReport),
                    "strict": True,
                }
            ),
        ),
    )

    # Print the provisioned vector store ID and registered agent version for reference.
    print(f"Persistent Vector Store ID: {vector_store.id}")
    print(f"Registered Agent: {agent.name} (version {agent.version})")
