"""Throttling (QoS), endpoints, proxy services and the registry."""
import time
from collections import deque
from pathlib import Path
from typing import Callable

import httpx
import yaml

from .formats import CONTENT_TYPES, build, format_from_content_type, render
from .mediators import Sequence, build_sequence
from .message import Fault, Message


class Throttle:
    """Sliding window: at most `limit` calls in any `window` seconds."""

    def __init__(self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.calls: deque[float] = deque()

    def check(self) -> None:
        now = self.clock()
        while self.calls and now - self.calls[0] >= self.window:
            self.calls.popleft()
        if len(self.calls) >= self.limit:
            raise Fault(429, "too many requests")
        self.calls.append(now)


class Endpoint:
    """The real service behind a proxy, with its own address and wire format."""

    def __init__(self, url: str, format: str = "json", timeout: float = 5.0):
        if format not in CONTENT_TYPES:
            raise ValueError(f"unknown endpoint format: {format}")
        self.url, self.format, self.timeout = url, format, timeout

    async def send(self, msg: Message, client: httpx.AsyncClient) -> Message:
        try:
            response = await client.post(
                self.url,
                content=render(msg.payload, self.format),
                headers={"Content-Type": CONTENT_TYPES[self.format]},
                timeout=self.timeout,
            )
        except httpx.TimeoutException as exc:
            raise Fault(504, "endpoint timed out") from exc
        except httpx.TransportError as exc:
            raise Fault(502, "endpoint is not reachable") from exc
        payload = build(response.content, format_from_content_type(response.headers.get("content-type", "")))
        if response.is_error:
            raise Fault(response.status_code, str(payload.get("error", "endpoint returned an error")))
        return Message(payload, dict(response.headers), dict(msg.properties))


class ProxyService:
    """What the client sees: in-sequence -> endpoint -> out-sequence."""

    def __init__(self, name: str, endpoint: Endpoint, in_sequence: Sequence, out_sequence: Sequence, throttle: Throttle):
        self.name, self.endpoint, self.throttle = name, endpoint, throttle
        self.in_sequence, self.out_sequence = in_sequence, out_sequence

    async def handle(self, msg: Message, client: httpx.AsyncClient) -> Message:
        msg.properties["service"] = self.name
        self.throttle.check()
        self.in_sequence.mediate(msg)
        reply = await self.endpoint.send(msg, client)
        self.out_sequence.mediate(reply)
        return reply


class Registry:
    """Holds the proxy services described in the YAML file."""

    def __init__(self, services: dict[str, ProxyService]):
        self.services = services

    @classmethod
    def from_dict(cls, config: dict) -> "Registry":
        return cls({
            name: ProxyService(
                name,
                Endpoint(**item["endpoint"]),
                build_sequence(item.get("in_sequence")),
                build_sequence(item.get("out_sequence")),
                Throttle(item.get("max_per_minute", 60)),
            )
            for name, item in config["services"].items()
        })

    @classmethod
    def from_file(cls, path: str | Path) -> "Registry":
        return cls.from_dict(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    def get(self, name: str) -> ProxyService:
        if name not in self.services:
            raise Fault(404, f"unknown service: {name}")
        return self.services[name]
