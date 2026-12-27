"""The internal message. Every wire format is converted to this before mediation."""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    payload: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)
    # Values that travel with the message but are never sent (Synapse calls them properties).
    properties: dict[str, Any] = field(default_factory=dict)


class Fault(Exception):
    """An error with an HTTP status, raised anywhere in the flow."""

    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status = status
        self.reason = reason
