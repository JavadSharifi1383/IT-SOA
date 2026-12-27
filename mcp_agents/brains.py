"""What decides the next step of an agent: a language model, or fixed rules for offline runs.

Both take the conversation and the tool list, and return an OpenAI-style assistant message.
"""
import asyncio
import json
import re
import time
from typing import Protocol


class Brain(Protocol):
    async def next_step(self, messages: list[dict], tools: list[dict]) -> dict: ...


class LLMBrain:
    """Any OpenAI-compatible API, such as OpenRouter or AvalAI."""

    def __init__(self, client, model: str, min_interval: float = 0.0):
        self.client, self.model = client, model
        # Free accounts allow only a few requests per minute, so calls can be spaced out.
        self.min_interval, self.next_call = min_interval, 0.0

    async def next_step(self, messages, tools):
        await asyncio.sleep(max(0.0, self.next_call - time.monotonic()))
        self.next_call = time.monotonic() + self.min_interval
        response = await self.client.chat.completions.create(model=self.model, messages=messages, tools=tools)
        message = response.choices[0].message
        step = {"role": "assistant", "content": message.content or ""}
        if message.tool_calls:
            step["tool_calls"] = [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in message.tool_calls
            ]
        return step


def _call(name: str, **arguments) -> dict:
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"call_{name}", "type": "function",
         "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def _say(text: str) -> dict:
    return {"role": "assistant", "content": text}


def _results(messages: list[dict]) -> dict[str, dict]:
    """Results of the tools used since the last user message, by tool name."""
    results: dict[str, dict] = {}
    for message in messages:
        if message["role"] == "user":
            results = {}
        elif message["role"] == "tool":
            results[message["tool_call_id"].removeprefix("call_")] = json.loads(message["content"])
    return results


def _parse_item(messages: list[dict]) -> tuple[str, int] | None:
    text = [m["content"] for m in messages if m["role"] == "user"][-1]
    match = re.search(r"(\d+)\s*x\s*([A-Za-z]+)", text)
    return (match[2].upper(), int(match[1])) if match else None


class SalesRules:
    """Offline stand-in for the sales agent's model. NOT a language model."""

    async def next_step(self, messages, tools):
        item, done = _parse_item(messages), _results(messages)
        if item is None:
            return _say("Please write the order like: 2 x LAPTOP")
        sku, quantity = item
        if "create_order" not in done:
            return _call("create_order", sku=sku, quantity=quantity)
        order = done["create_order"]
        if "error" in order:
            return _say(f"Order not created: {order['error']}")
        if "ask_warehouse" not in done:
            return _call("ask_warehouse", message=f"Please reserve {quantity} x {sku} for order {order['order_id']}.")
        answer = done["ask_warehouse"]["answer"]
        action = "confirm_order" if answer.startswith("RESERVED") else "reject_order"
        if action not in done:
            return _call(action, order_id=order["order_id"])
        return _say(f"Order {order['order_id']} is {done[action].get('status', 'in error')}. Warehouse said: {answer}")


class WarehouseRules:
    """Offline stand-in for the warehouse agent's model. NOT a language model."""

    async def next_step(self, messages, tools):
        item, done = _parse_item(messages), _results(messages)
        if item is None:
            return _say("REFUSED: I need a quantity and an item.")
        sku, quantity = item
        if "check_stock" not in done:
            return _call("check_stock", sku=sku)
        stock = done["check_stock"]
        if "error" in stock:
            return _say(f"REFUSED: {stock['error']}")
        if stock["available"] < quantity:
            return _say(f"REFUSED: only {stock['available']} of {sku} available.")
        if "reserve_stock" not in done:
            return _call("reserve_stock", sku=sku, quantity=quantity)
        result = done["reserve_stock"]
        if not result.get("reserved"):
            return _say("REFUSED: the stock changed, please try again.")
        return _say(f"RESERVED: {quantity} x {sku}, {result['available']} left.")
