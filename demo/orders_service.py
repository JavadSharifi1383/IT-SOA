"""Demo backend 1: a modern orders service that speaks JSON."""
from itertools import count

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="orders")
orders: dict[int, dict] = {}
ids = count(1)


@app.post("/orders")
def handle(body: dict):
    action = body.get("action")
    if action == "create":
        quantity = body.get("quantity")
        if not body.get("sku") or type(quantity) is not int or quantity < 1:
            return JSONResponse({"error": "sku and a positive quantity are required"}, 422)
        order = {"order_id": next(ids), "sku": body["sku"], "quantity": quantity, "status": "pending"}
        orders[order["order_id"]] = order
        return order
    order = orders.get(body.get("order_id"))
    if order is None:
        return JSONResponse({"error": "order not found"}, 404)
    if action in ("confirm", "reject"):
        if order["status"] != "pending":
            return JSONResponse({"error": f"order is already {order['status']}"}, 409)
        order["status"] = "confirmed" if action == "confirm" else "rejected"
    return order
