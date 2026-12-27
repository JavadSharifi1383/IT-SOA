import asyncio
import json

import httpx
from mcp import Client
from openai import AsyncOpenAI

from mcp_agents import inventory_server, orders_server
from mcp_agents.agent import Agent
from mcp_agents.brains import LLMBrain, WarehouseRules


def test_mcp_servers_expose_their_tools():
    async def names(server):
        async with Client(server) as client:
            return {tool.name for tool in (await client.list_tools()).tools}
    assert asyncio.run(names(orders_server.server)) == {"create_order", "confirm_order", "reject_order"}
    assert asyncio.run(names(inventory_server.server)) == {"check_stock", "reserve_stock"}


def fake_bus(stock):
    async def call(service, **payload):
        if payload["action"] == "reserve":
            return {"sku": payload["sku"], "reserved": True, "available": stock - payload["quantity"]}
        return {"sku": payload["sku"], "available": stock}
    return call


def test_warehouse_agent_reserves_or_refuses(monkeypatch):
    monkeypatch.setattr(inventory_server, "call_bus", fake_bus(3))

    async def ask(text):
        async with Client(inventory_server.server) as client:
            return await Agent("warehouse", "", WarehouseRules(), client).ask(text)
    assert asyncio.run(ask("reserve 2 x MOUSE")) == "RESERVED: 2 x MOUSE, 1 left."
    assert asyncio.run(ask("reserve 4 x MOUSE")).startswith("REFUSED")


def test_llm_brain_runs_the_tool_loop(monkeypatch):
    """A fake OpenAI-compatible API: checks our side of the protocol, not a real model."""
    monkeypatch.setattr(inventory_server, "call_bus", fake_bus(3))
    sent = []

    def api(request):
        body = json.loads(request.content)
        sent.append(body)
        if len(sent) == 1:
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "x1", "type": "function", "function": {"name": "check_stock", "arguments": '{"sku": "MOUSE"}'}}]}
        else:
            message = {"role": "assistant", "content": "RESERVED"}
        return httpx.Response(200, json={"id": "1", "object": "chat.completion", "created": 0, "model": "m",
                                         "choices": [{"index": 0, "finish_reason": "stop", "message": message}]})

    async def go():
        api_client = AsyncOpenAI(api_key="test", base_url="http://llm.test/v1",
                                 http_client=httpx.AsyncClient(transport=httpx.MockTransport(api)))
        async with Client(inventory_server.server) as client:
            return await Agent("warehouse", "role", LLMBrain(api_client, "m"), client).ask("hello")
    assert asyncio.run(go()) == "RESERVED"
    assert {tool["function"]["name"] for tool in sent[0]["tools"]} == {"check_stock", "reserve_stock"}
    assert json.loads(sent[1]["messages"][-1]["content"]) == {"sku": "MOUSE", "available": 3}
