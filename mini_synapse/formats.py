"""Message builders (bytes -> dict) and message formatters (dict -> bytes)."""
import json
import xml.etree.ElementTree as ET
from typing import Any

from .message import Fault

CONTENT_TYPES = {"json": "application/json", "xml": "application/xml"}


def format_from_content_type(content_type: str) -> str:
    value = content_type.split(";")[0].strip().lower()
    if value in ("application/xml", "text/xml"):
        return "xml"
    if value in ("application/json", ""):
        return "json"
    raise Fault(415, f"unsupported content type: {value}")


def build(body: bytes, fmt: str) -> dict[str, Any]:
    """Message builder."""
    try:
        data = json.loads(body) if fmt == "json" else _xml_to_dict(body)
    except (ValueError, ET.ParseError) as exc:
        raise Fault(400, f"invalid {fmt} payload") from exc
    if not isinstance(data, dict):
        raise Fault(400, "payload must be an object")
    return data


def render(payload: dict[str, Any], fmt: str) -> bytes:
    """Message formatter."""
    if fmt == "json":
        return json.dumps(payload, ensure_ascii=False).encode()
    root = ET.Element("message")
    for key, value in payload.items():
        ET.SubElement(root, key).text = "" if value is None else str(value)
    return ET.tostring(root, encoding="utf-8")


def _xml_to_dict(body: bytes) -> dict[str, Any]:
    # A DTD is never needed here and is the basis of entity-expansion attacks.
    if b"<!DOCTYPE" in body.upper():
        raise ValueError("DTD is not allowed")
    # Flat XML only: <message><sku>A</sku></message>. All values are strings.
    return {child.tag: child.text or "" for child in ET.fromstring(body)}
