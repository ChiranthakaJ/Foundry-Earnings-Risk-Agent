"""
Tier 2: Document-Grounded RAG (`FileSearchTool`) + Deterministic Financial Math (`FunctionTool`).

Demonstrates an enterprise hybrid architecture for capital markets risk analysis:
1. Grounds retrieval in a multi-section earnings filing indexed inside a Foundry Vector Store
   (`FileSearchTool`) rather than relying on inline prompts or parametric model memory.
2. Delegates all credit covenant and liquidity ratio calculations to a deterministic Python
   `FunctionTool` (`evaluate_credit_covenants`), eliminating LLM arithmetic hallucinations.
3. Enforces the shared `EarningsRiskReport` Pydantic JSON Schema on the final synthesized output
   and cleans up temporary vector store resources in a `finally` block for zero ongoing storage cost.

Disclaimer: All company names, tickers, and financial figures are fictional demo data.
"""

# Import json to serialize calculated covenant results and parse model tool-call arguments.
import json

# Import os to access environment variables for the Foundry project endpoint and deployment name.
import os

# Import Path to build cross-platform file paths for the synthetic filing document.
from pathlib import Path

# Import load_dotenv to load local environment settings from .env into os.environ.
from dotenv import load_dotenv

# Import DefaultAzureCredential for Entra ID / Azure CLI / managed identity authentication.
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

# Import the Pydantic output model used to enforce and validate the final risk report structure.
from schemas.risk_report import EarningsRiskReport

# Load local environment variables from .env before reading configuration values.
load_dotenv()

# Path to Fabrikam's Q3 2026 synthetic earnings filing used for grounded retrieval.
FILING_PATH = Path("data/fabrikam_q3_2026_filing.md")


def _strict_schema(model_cls) -> dict:
    """
    Normalizes a Pydantic JSON Schema for Azure OpenAI Structured Outputs (`strict: True`).

    Explicitly sets `additionalProperties: false` on the root schema and every nested
    `$defs` model so the decoding grammar prevents unapproved properties.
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


def evaluate_credit_covenants(
    total_debt_millions: float,
    cash_millions: float,
    ttm_ebitda_millions: float,
    revolver_drawn_millions: float,
    revolver_limit_millions: float,
    max_net_leverage: float = 3.0,
    min_liquidity_millions: float = 175.0,
) -> str:
    """
    Deterministic Python financial calculator exposed to the Foundry agent as a `FunctionTool`.

    Separating arithmetic from LLM reasoning guarantees exact institutional covenant metrics
    (Net Leverage Ratio, Liquidity Buffer, and Revolver Clean-Down breach detection) without
    floating-point approximation or hallucinated ratios.
    """
    # Compute net debt, net leverage ratio, undrawn revolver capacity, liquidity buffer, and revolver usage %.
    net_debt = round(total_debt_millions - cash_millions, 2)
    net_leverage = round(net_debt / ttm_ebitda_millions, 2)
    undrawn_revolver = round(revolver_limit_millions - revolver_drawn_millions, 2)
    liquidity_buffer = round(cash_millions + undrawn_revolver, 2)
    revolver_util_pct = round((revolver_drawn_millions / revolver_limit_millions) * 100, 1)

    # Assemble all computed metrics, headroom/cushion values, and covenant breach flags into one dictionary.
    result = {
        "net_debt_millions": net_debt,
        "net_leverage_ratio": net_leverage,
        "max_allowed_leverage": max_net_leverage,
        "leverage_headroom": round(max_net_leverage - net_leverage, 2),
        "liquidity_buffer_millions": liquidity_buffer,
        "min_required_liquidity_millions": min_liquidity_millions,
        "liquidity_cushion_millions": round(liquidity_buffer - min_liquidity_millions, 2),
        "revolver_utilization_pct": revolver_util_pct,
        "clean_down_trigger_breached": revolver_util_pct > 80.0,
        "covenant_compliant": (
            net_leverage <= max_net_leverage and liquidity_buffer >= min_liquidity_millions
        ),
    }

    # Return the result dictionary as a JSON string for the model's `function_call_output`.
    return json.dumps(result)


def run_tools_rag_analysis() -> None:
    """Indexes the synthetic Q3 filing, executes the RAG + FunctionTool agent loop, and validates output."""
    # Fail fast with a clear path message if the expected filing file is missing.
    if not FILING_PATH.exists():
        raise FileNotFoundError(f"Synthetic filing not found at {FILING_PATH.resolve()}")

    # Open managed Azure credentials, Foundry project client, and OpenAI client contexts.
    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(
            endpoint=os.environ["AZURE_AI_PROJECT_ENDPOINT"],
            credential=credential,
        ) as project_client,
        project_client.get_openai_client() as openai_client,
    ):
        # 1. Create an isolated Foundry Vector Store and poll until chunking/embedding completes.
        #    Files under 1 GB incur $0.00 storage cost under Foundry's included allowance.
        vector_store = openai_client.vector_stores.create(name="fabrikam-q3-2026-filings")
        with FILING_PATH.open("rb") as filing_stream:
            openai_client.vector_stores.files.upload_and_poll(
                vector_store_id=vector_store.id,
                file=filing_stream,
            )

        try:
            # 2. Declare a strict JSON Schema `FunctionTool` contract so the model passes
            #    exact typed arguments extracted from the filing into Python.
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
                    "required": [
                        "total_debt_millions",
                        "cash_millions",
                        "ttm_ebitda_millions",
                        "revolver_drawn_millions",
                        "revolver_limit_millions",
                        "max_net_leverage",
                        "min_liquidity_millions",
                    ],
                    "additionalProperties": False,
                },
                strict=True,
            )

            # 3. Register a versioned agent combining server-side `FileSearchTool` retrieval,
            #    client-side `FunctionTool` execution, and strict `EarningsRiskReport` formatting.
            agent = project_client.agents.create_version(
                agent_name="earnings-risk-analyst-rag",
                definition=PromptAgentDefinition(
                    model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
                    instructions=(
                        "You are an institutional capital markets risk analyst. "
                        "Use file_search to retrieve exact balance sheet figures and maintenance covenants "
                        "for Fabrikam Industrial Systems (FBRK), then invoke evaluate_credit_covenants "
                        "to compute deterministic ratios before generating the final structured report."
                    ),
                    tools=[
                        FileSearchTool(vector_store_ids=[vector_store.id]),
                        covenant_tool,
                    ],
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

            # 4. Run a stateful Foundry Conversation so tool outputs remain linked to the
            #    retrieved document context across multi-step reasoning turns.
            conversation = openai_client.conversations.create()
            response = openai_client.responses.create(
                conversation=conversation.id,
                input=(
                    "Retrieve Fabrikam Industrial Systems (FBRK) Q3 2026 financial metrics and credit covenants, "
                    "run evaluate_credit_covenants, and return the structured risk assessment."
                ),
                extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
            )

            # 5. Fulfill any client-side `function_call` requests emitted by the agent until
            #    the model produces its final schema-compliant JSON response.
            while True:
                # Extract any function call items from the current response output.
                tool_calls = [item for item in response.output if item.type == "function_call"]

                # Stop looping once the model no longer requests tool calls.
                if not tool_calls:
                    break

                # Execute each requested tool call in Python and collect the outputs.
                tool_outputs = []
                for call in tool_calls:
                    args = json.loads(call.arguments)
                    print(f"[Tool Executed] {call.name}({args})")
                    output = evaluate_credit_covenants(**args)
                    print(f"[Tool Result]   {output}")
                    tool_outputs.append(
                        {
                            "type": "function_call_output",
                            "call_id": call.call_id,
                            "output": output,
                        }
                    )

                # Feed tool outputs back into the same conversation so the model can finish synthesis.
                response = openai_client.responses.create(
                    conversation=conversation.id,
                    input=tool_outputs,
                    extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
                )

            # Validate the final JSON response against `EarningsRiskReport` and print the output.
            report = EarningsRiskReport.model_validate_json(response.output_text)
            print(f"\nAgent: {agent.name} (version {agent.version})")
            print(report.model_dump_json(indent=2))

        finally:
            # 6. FinOps hygiene: delete the temporary Vector Store after analysis completes.
            openai_client.vector_stores.delete(vector_store.id)


# Run the RAG + FunctionTool pipeline when executed directly as a script.
if __name__ == "__main__":
    run_tools_rag_analysis()
