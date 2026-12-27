"""MCP server 2: tools of the inventory service."""
from mcp.server import MCPServer

from mcp_agents.bus_client import call_bus

server = MCPServer("inventory", log_level="WARNING")


@server.tool()
async def check_stock(sku: str) -> dict:
    """Return how many units of an item are available."""
    return await call_bus("inventory", action="check", sku=sku)


@server.tool()
async def reserve_stock(sku: str, quantity: int) -> dict:
    """Reserve units of an item. `reserved` is false when there is not enough stock."""
    return await call_bus("inventory", action="reserve", sku=sku, quantity=quantity)


if __name__ == "__main__":
    server.run("stdio")
