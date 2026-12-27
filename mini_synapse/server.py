"""HTTP transport: receives requests and hands them to the mediation engine."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response

from .engine import Registry
from .formats import CONTENT_TYPES, build, format_from_content_type, render
from .message import Fault, Message

CONFIG = Path(__file__).with_name("config.yaml")


def create_app(registry: Registry, client: httpx.AsyncClient | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # trust_env=False: calls to local services must not go through a system proxy or VPN.
        app.state.client = client or httpx.AsyncClient(trust_env=False)
        yield
        await app.state.client.aclose()

    app = FastAPI(title="mini-synapse", lifespan=lifespan)

    @app.get("/services")
    def list_services() -> list[str]:
        return sorted(registry.services)

    @app.post("/services/{name}")
    async def call_service(name: str, request: Request) -> Response:
        fmt = "json"
        try:
            fmt = format_from_content_type(request.headers.get("content-type", ""))
            msg = Message(build(await request.body(), fmt), dict(request.headers))
            reply = await registry.get(name).handle(msg, app.state.client)
            status, payload = 200, reply.payload
        except Fault as fault:
            status, payload = fault.status, {"error": fault.reason}
        # The client gets its answer in the same format it used.
        return Response(render(payload, fmt), status, media_type=CONTENT_TYPES[fmt])

    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
app = create_app(Registry.from_file(CONFIG))
