"""Mediators: small steps that read or change a message."""
import logging
from abc import ABC, abstractmethod
from typing import Any

from .message import Fault, Message

log = logging.getLogger("mini_synapse")


class Mediator(ABC):
    @abstractmethod
    def mediate(self, msg: Message) -> None:
        """Change the message in place, or raise Fault to stop the flow."""


class LogMediator(Mediator):
    def __init__(self, text: str):
        self.text = text

    def mediate(self, msg: Message) -> None:
        log.info("[%s] %s payload=%s", msg.properties.get("service", "-"), self.text, msg.payload)


class FilterMediator(Mediator):
    """Let the message pass only if the field exists and, optionally, has an allowed value."""

    def __init__(self, field: str, allowed: list[Any] | None = None):
        self.field = field
        self.allowed = allowed

    def mediate(self, msg: Message) -> None:
        value = msg.payload.get(self.field)
        if value is None or value == "":
            raise Fault(422, f"missing field: {self.field}")
        if self.allowed is not None and value not in self.allowed:
            raise Fault(422, f"value not allowed for {self.field}: {value}")


class TransformMediator(Mediator):
    """Rename fields and convert types, so two services can keep their own vocabularies."""

    CASTS = {
        "int": int,
        "str": str,
        "bool": lambda value: str(value).strip().lower() in ("true", "1", "yes"),
    }

    def __init__(self, rename: dict[str, str] | None = None, cast: dict[str, str] | None = None):
        self.rename = rename or {}
        self.cast = cast or {}

    def mediate(self, msg: Message) -> None:
        payload = {self.rename.get(key, key): value for key, value in msg.payload.items()}
        for field, kind in self.cast.items():
            if field in payload:
                try:
                    payload[field] = self.CASTS[kind](payload[field])
                except (TypeError, ValueError) as exc:
                    raise Fault(422, f"field {field} is not a valid {kind}") from exc
        msg.payload = payload


class EnrichMediator(Mediator):
    """Add fixed fields to the payload."""

    def __init__(self, fields: dict[str, Any] | None = None):
        self.fields = fields or {}

    def mediate(self, msg: Message) -> None:
        msg.payload.update(self.fields)


class Sequence(Mediator):
    """An ordered list of mediators. A sequence is itself a mediator."""

    def __init__(self, mediators: list[Mediator]):
        self.mediators = mediators

    def mediate(self, msg: Message) -> None:
        for mediator in self.mediators:
            mediator.mediate(msg)


MEDIATORS: dict[str, type[Mediator]] = {
    "log": LogMediator,
    "filter": FilterMediator,
    "transform": TransformMediator,
    "enrich": EnrichMediator,
}


def build_sequence(items: list[dict[str, dict]] | None) -> Sequence:
    """Create a sequence from config, for example [{"log": {"text": "in"}}]."""
    mediators = []
    for item in items or []:
        (name, options), = item.items()
        if name not in MEDIATORS:
            raise ValueError(f"unknown mediator: {name}")
        mediators.append(MEDIATORS[name](**(options or {})))
    return Sequence(mediators)
