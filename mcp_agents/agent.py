"""An agent: a brain, the tools of one MCP server, and optionally a colleague to ask."""
import json
from typing import Awaitable, Callable

from mcp import Client

from .brains import Brain

LocalTool = tuple[dict, Callable[..., Awaitable[dict]]]


class Agent:
    def __init__(self, name: str, role: str, brain: Brain, mcp: Client,
                 local_tools: dict[str, LocalTool] | None = None, max_steps: int = 8):
        self.name, self.brain, self.mcp = name, brain, mcp
        self.local_tools = local_tools or {}
        self.max_steps = max_steps
        self.messages: list[dict] = [{"role": "system", "content": role}]

    async def _tools(self) -> list[dict]:
        listed = (await self.mcp.list_tools()).tools
        tools = [{"name": t.name, "description": t.description or "", "parameters": t.input_schema} for t in listed]
        tools += [schema for schema, _ in self.local_tools.values()]
        return [{"type": "function", "function": t} for t in tools]

    async def _run_tool(self, name: str, arguments: str) -> dict:
        try:
            values = json.loads(arguments or "{}")
            if name in self.local_tools:
                return await self.local_tools[name][1](**values)
            result = await self.mcp.call_tool(name, values)
        except Exception as exc:  # a model can send bad names or arguments: tell it, do not crash
            return {"error": f"{type(exc).__name__}: {exc}"}
        text = "".join(getattr(part, "text", "") for part in result.content)
        if result.is_error:
            return {"error": text}
        return json.loads(text)

    async def ask(self, text: str) -> str:
        """Give the agent a message and return its final answer."""
        print(f"\n[-> {self.name}] {text}")
        self.messages.append({"role": "user", "content": text})
        tools = await self._tools()
        for _ in range(self.max_steps):
            step = await self.brain.next_step(self.messages, tools)
            self.messages.append(step)
            if not step.get("tool_calls"):
                print(f"[{self.name} ->] {step['content']}")
                return step["content"]
            for call in step["tool_calls"]:
                name, arguments = call["function"]["name"], call["function"]["arguments"]
                print(f"  {self.name} calls {name}({arguments})")
                result = await self._run_tool(name, arguments)
                print(f"  {name} returned {json.dumps(result, ensure_ascii=False)}")
                self.messages.append({"role": "tool", "tool_call_id": call["id"],
                                      "content": json.dumps(result, ensure_ascii=False)})
        raise RuntimeError(f"{self.name} did not finish in {self.max_steps} steps")
