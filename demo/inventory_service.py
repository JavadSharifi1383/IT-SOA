"""Demo backend 2: an old inventory service that only speaks XML."""
import xml.etree.ElementTree as ET

from fastapi import FastAPI, Request, Response

app = FastAPI(title="inventory")
stock = {"LAPTOP": 5, "MOUSE": 40, "MONITOR": 0}


def xml(status: int = 200, **fields) -> Response:
    root = ET.Element("message")
    for key, value in fields.items():
        ET.SubElement(root, key).text = str(value)
    return Response(ET.tostring(root), status, media_type="application/xml")


@app.post("/inventory")
async def handle(request: Request) -> Response:
    try:
        data = {child.tag: child.text or "" for child in ET.fromstring(await request.body())}
        qty = int(data.get("qty") or 0)
    except (ET.ParseError, ValueError):
        return xml(400, error="invalid XML request")
    code = data.get("item_code", "")
    if code not in stock:
        return xml(404, error=f"unknown item: {code}")
    if data.get("action") == "reserve":
        if qty < 1:
            return xml(422, error="qty must be positive")
        ok = stock[code] >= qty
        if ok:
            stock[code] -= qty
        return xml(item_code=code, reserved=str(ok).lower(), qty_on_hand=stock[code])
    return xml(item_code=code, qty_on_hand=stock[code])
