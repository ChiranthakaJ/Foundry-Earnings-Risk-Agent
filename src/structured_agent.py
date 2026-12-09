"""
Tier 1: Deterministic Structured Extraction with Microsoft Foundry Agent Service.

Demonstrates how to register a versioned, declarative Prompt Agent in Microsoft Foundry
and bind its output to a strict Pydantic JSON Schema contract—eliminating brittle regex
parsing and ensuring zero-hallucination schema compliance for capital markets workflows.

Disclaimer: All company names, tickers, and financial figures in this script are
fictional and created solely for architectural demonstration purposes.
"""

# Import os to read environment variables such as the Foundry project endpoint and model deployment.
import os

# Import load_dotenv to load local environment settings from .env into os.environ.
from dotenv import load_dotenv

# Import DefaultAzureCredential for Entra ID / Azure CLI / managed identity authentication without API keys.
from azure.identity import DefaultAzureCredential

# Import AIProjectClient to connect to the Azure AI Foundry project and get a project-scoped OpenAI client.
from azure.ai.projects import AIProjectClient

# Import model definitions for configuring a declarative prompt agent, reasoning effort, and JSON output format.
from azure.ai.projects.models import (
    PromptAgentDefinition,
    PromptAgentDefinitionTextOptions,
    Reasoning,
)

# Import the Pydantic output model used to generate the strict JSON schema and validate responses.
from schemas.risk_report import EarningsRiskReport

# Load local environment variables (.env) containing the Foundry project endpoint and deployment name.
# In production (e.g., Azure Container Apps), these values are injected via managed platform config.
load_dotenv()

# Application-level entity registry paired with the Pydantic Literal whitelist to enforce
# prompt-level and schema-level scope boundaries.
WHITELISTED_COMPANIES = {
    "FBRK": "Fabrikam Industrial Systems",
    "CNTS": "Contoso Global Logistics",
    "NWND": "Northwind Maritime Group",
}

# Synthetic Q3 earnings excerpt designed to test multi-factor risk extraction across
# supply chain bottlenecks, unhedged FX exposure, and short-term credit facility strain.
SAMPLE_FILING = """
Q3 Synthetic Earnings Release — Fabrikam Industrial Systems (Ticker: FBRK):
Revenue grew 3.8% YoY to $940M, while gross margin narrowed by 190 bps to 24.1%
due to specialty alloy component bottlenecks and a $31M unhedged JPY/USD supplier payable loss.
Short-term revolving credit facility drawdowns rose from 40% to 82% ahead of Q4 equipment lease maturities.
"""


def _strict_schema(model_cls) -> dict:
    """
    Normalizes a Pydantic JSON Schema for Azure OpenAI Structured Outputs (`strict: True`).

    Azure's strict JSON Schema validator requires every object node—including nested `$defs`
    models like `RiskFactor`—to explicitly declare `additionalProperties: false` so the
    decoding grammar prevents unexpected fields from being generated.
    """
    # Generate the base JSON Schema dictionary from the Pydantic model class.
    schema = model_cls.model_json_schema()

    # Disallow extra undeclared properties at the root object level.
    schema["additionalProperties"] = False

    # Walk nested model definitions in `$defs` and disallow extra properties on every object schema.
    for defn in schema.get("$defs", {}).values():
        if defn.get("type") == "object":
            defn["additionalProperties"] = False

    # Return the normalized schema dictionary ready for `strict: True` structured output.
    return schema


def run_structured_analysis() -> None:
    """Registers a versioned Foundry agent and executes a schema-enforced risk analysis."""
    # Format the allowed issuers as "Company Name (TICKER)" for inclusion in the agent instructions.
    allowed_list = ", ".join(
        f"{name} ({ticker})" for ticker, name in WHITELISTED_COMPANIES.items()
    )

    # Authenticate via Entra ID (DefaultAzureCredential picks up `az login` locally and
    # Managed Identity in Azure, avoiding hardcoded API keys in source control).
    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(
            endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
            credential=credential,
        ) as project_client,
    ):
        # Register an immutable, versioned agent definition in Foundry rather than passing
        # ad-hoc system prompts per request—enabling auditability and lifecycle governance.
        # Note: Reasoning effort and output format are bound to the agent definition itself
        # because Foundry's Responses API enforces agent-level configuration when `agent_reference` is used.
        agent = project_client.agents.create_version(
            agent_name="earnings-risk-analyst",
            definition=PromptAgentDefinition(
                model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
                instructions=(
                    "You are an institutional capital markets risk analyst. "
                    f"Only analyze filings belonging to whitelisted entities: {allowed_list}. "
                    "Extract strictly grounded risk factors from the provided earnings text."
                ),
                reasoning=Reasoning(effort="low"),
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

        # Acquire a project-scoped OpenAI client to invoke the Foundry Responses API against
        # our registered agent version.
        with project_client.get_openai_client() as openai_client:
            # Send the sample filing prompt to the registered `earnings-risk-analyst` agent.
            response = openai_client.responses.create(
                input=f"Analyze this filing and return a structured risk report:\n{SAMPLE_FILING}",
                extra_body={
                    "agent_reference": {"name": agent.name, "type": "agent_reference"}
                },
            )

        # Deserialize and validate the raw JSON string back into the Pydantic domain model
        # to guarantee type safety and field constraints (e.g., score bounds) before output.
        report = EarningsRiskReport.model_validate_json(response.output_text)

        # Print the registered agent name/version and the pretty-printed validated JSON report.
        print(f"Agent: {agent.name} (version {agent.version})")
        print(report.model_dump_json(indent=2))


# Execute the structured analysis runner when the script is run directly.
if __name__ == "__main__":
    run_structured_analysis()
