"""Scenario: the sales agent and the warehouse agent complete an order together."""
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

from .agent import Agent
from .brains import LLMBrain, SalesRules, WarehouseRules

ROOT = Path(__file__).resolve().parent.parent

CATALOG = """
The only item codes are LAPTOP, MOUSE and MONITOR. Always use the exact code, whatever language the
request is in. Never guess another code. If the item is not in this list, say so and do not order it."""

SALES_ROLE = """You are the sales agent. For each customer request: create the order, ask the warehouse
agent to reserve the stock, then confirm the order if it was reserved or reject it if it was not.
You cannot see the stock yourself. Finish with one short sentence for the customer.""" + CATALOG

WAREHOUSE_ROLE = """You are the warehouse agent. Check the stock and reserve what you are asked for.
Never reserve less than requested. Start your final answer with RESERVED or REFUSED and give the reason.""" + CATALOG

ASK_WAREHOUSE = {
    "name": "ask_warehouse",
    "description": "Send a message to the warehouse agent and get its answer.",
    "parameters": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]},
}


def make_brains():
    """Use a language model if a key is set in .env; otherwise use the offline rules."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    key, model = os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL")
    if key and model:
        from openai import AsyncOpenAI
        interval = float(os.getenv("LLM_SECONDS_BETWEEN_CALLS") or 0)
        brain = LLMBrain(AsyncOpenAI(api_key=key, base_url=os.getenv("LLM_BASE_URL")), model, interval)
        return f"language model: {model}", brain, brain
    return "offline rules (no LLM_API_KEY and LLM_MODEL in .env)", SalesRules(), WarehouseRules()


def _server(module: str) -> StdioServerParameters:
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    env.pop("LLM_API_KEY", None)  # the MCP servers do not need the key
    return StdioServerParameters(command=sys.executable, args=["-m", module], env=env, cwd=str(ROOT))


async def run(requests: list[str]) -> list[str]:
    mode, sales_brain, warehouse_brain = make_brains()
    print(f"Mode: {mode}")
    async with Client(_server("mcp_agents.orders_server")) as orders, \
            Client(_server("mcp_agents.inventory_server")) as inventory:
        warehouse = Agent("warehouse", WAREHOUSE_ROLE, warehouse_brain, inventory)

        async def ask_warehouse(message: str) -> dict:
            return {"answer": await warehouse.ask(message)}

        sales = Agent("sales", SALES_ROLE, sales_brain, orders,
                      {"ask_warehouse": (ASK_WAREHOUSE, ask_warehouse)})
        return [await sales.ask(request) for request in requests]
