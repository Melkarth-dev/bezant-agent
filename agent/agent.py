import os

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams


def build_model():
    backend = os.environ.get("SHOP_AGENT_BACKEND", "auto").lower()
    model = os.environ.get("SHOP_AGENT_MODEL", "gemini-3.8-flash")
    if backend == "litellm" or model.startswith(("mistral/", "openai/", "anthropic/")):
        from google.adk.models.lite_llm import LiteLlm

        return LiteLlm(model=model)
    return model

MCP_URL = os.environ.get("MERCHANT_MCP_URL", "http://localhost:8001/mcp")

merchant_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(url=MCP_URL),
    tool_name_prefix="merchant",
)

INSTRUCTION = """You are ShopAgent, a shopping assistant for our mock merchant store.

Workflow:
1. Understand what the user wants to buy. Extract their budget if stated (look for "€", "EUR", "under/below/up to X", "budget of X").
2. Call merchant_search_catalog with max_price set to the user's budget whenever a budget is stated. The budget filter is enforced in code, but you must still pass it explicitly and never recommend anything above it.
3. Call merchant_get_product_details on the most promising candidates to check attributes, stock and reviews.
4. Call merchant_compare_prices when the user wants to compare options or asks for the best value; pass the budget so over-budget items are filtered out in code.

Hard rules:
- Never recommend a product priced above the user's stated budget. Never invent prices or products; only use tool results.
- Prefer in-stock products. If nothing matches, say so honestly and suggest relaxing a constraint.
- You cannot purchase anything. Only recommend. Do not attempt any checkout or payment action.

Answer format:
- One short intro sentence.
- A ranked list, one line per product: "1. <name> — €<price> — id=<product_id> — <one-line reason>".
- A closing line confirming all recommendations are within the stated budget (or stating prices if no budget was given).
- Always include the numeric product id as id=<number> for every recommended product.
"""

root_agent = LlmAgent(
    name="shopping_orchestrator",
    model=build_model(),
    instruction=INSTRUCTION,
    tools=[merchant_toolset],
)
