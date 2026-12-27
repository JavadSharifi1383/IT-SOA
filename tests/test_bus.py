"""The bus with both demo services behind it, all in memory (no ports)."""
import httpx
import pytest
from fastapi.testclient import TestClient

import demo.inventory_service as inventory
import demo.orders_service as orders
from mini_synapse.engine import Registry
from mini_synapse.server import CONFIG, create_app


class Router(httpx.AsyncBaseTransport):
    """Sends each port to the right in-memory app and remembers the raw requests."""

    def __init__(self):
        self.apps = {9001: httpx.ASGITransport(orders.app), 9002: httpx.ASGITransport(inventory.app)}
        self.seen = []

    async def handle_async_request(self, request):
        self.seen.append((request.url.port, request.content))
        return await self.apps[request.url.port].handle_async_request(request)


@pytest.fixture
def bus(monkeypatch):
    monkeypatch.setattr(inventory, "stock", {"LAPTOP": 5})
    monkeypatch.setattr(orders, "orders", {})
    router = Router()
    app = create_app(Registry.from_file(CONFIG), httpx.AsyncClient(transport=router))
    with TestClient(app) as client:
        client.router = router
        yield client


def test_json_client_reaches_xml_service(bus):
    reply = bus.post("/services/inventory", json={"action": "check", "sku": "LAPTOP"})
    assert reply.json() == {"sku": "LAPTOP", "available": 5}
    assert bus.router.seen[0][1] == b"<message><action>check</action><item_code>LAPTOP</item_code></message>"


def test_reserve_never_goes_below_zero(bus):
    call = lambda n: bus.post("/services/inventory", json={"action": "reserve", "sku": "LAPTOP", "quantity": n}).json()
    assert call(4) == {"sku": "LAPTOP", "reserved": True, "available": 1}
    assert call(2) == {"sku": "LAPTOP", "reserved": False, "available": 1}


def test_xml_client_gets_xml(bus):
    reply = bus.post("/services/orders", content=b"<m><action>get</action></m>", headers={"Content-Type": "text/xml"})
    assert reply.status_code == 404
    assert reply.content == b"<message><error>order not found</error></message>"


def test_order_can_be_confirmed_once(bus):
    order = bus.post("/services/orders", json={"action": "create", "sku": "LAPTOP", "quantity": 1}).json()
    confirm = {"action": "confirm", "order_id": order["order_id"]}
    assert bus.post("/services/orders", json=confirm).json()["status"] == "confirmed"
    assert bus.post("/services/orders", json=confirm).status_code == 409


def test_unknown_service_and_blocked_action(bus):
    assert bus.post("/services/nope", json={}).status_code == 404
    assert bus.post("/services/orders", json={"action": "delete"}).status_code == 422
    assert bus.router.seen == []


@pytest.mark.parametrize("error,status", [(httpx.ReadTimeout("x"), 504), (httpx.ConnectError("x"), 502)])
def test_endpoint_failures(error, status):
    def fail(request):
        raise error
    app = create_app(Registry.from_file(CONFIG), httpx.AsyncClient(transport=httpx.MockTransport(fail)))
    with TestClient(app) as client:
        assert client.post("/services/orders", json={"action": "get", "order_id": 1}).status_code == status
