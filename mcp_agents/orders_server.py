"""MCP server 1: tools of the orders service."""
from mcp.server import MCPServer

from mcp_agents.bus_client import call_bus

server = MCPServer("orders", log_level="WARNING")


@server.tool()
async def create_order(sku: str, quantity: int) -> dict:
    """Create a pending order. Returns the order with its order_id."""
    return await call_bus("orders", action="create", sku=sku, quantity=quantity)


@server.tool()
async def confirm_order(order_id: int) -> dict:
    """Confirm a pending order. Only call this after the warehouse has reserved the stock."""
    return await call_bus("orders", action="confirm", order_id=order_id)


@server.tool()
async def reject_order(order_id: int) -> dict:
    """Reject a pending order that cannot be supplied."""
    return await call_bus("orders", action="reject", order_id=order_id)


if __name__ == "__main__":
    server.run("stdio")
