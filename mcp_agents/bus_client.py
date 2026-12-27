"""Both MCP servers reach their service through the bus, never directly."""
import os

import httpx

BUS_URL = os.getenv("BUS_URL", "http://127.0.0.1:8280")


async def call_bus(service: str, **payload) -> dict:
    async with httpx.AsyncClient(trust_env=False, timeout=10) as client:
        response = await client.post(f"{BUS_URL}/services/{service}", json=payload)
    # Business errors go back to the agent as data, so that it can react to them.
    return response.json()
