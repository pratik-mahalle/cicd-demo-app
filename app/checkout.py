"""Minimal checkout service for CI/CD demo."""
from functools import reduce
from flask import Flask, jsonify, request

app = Flask(__name__)


def calculate_total(items, discount_percent=0):
    """Calculate order total with optional discount.

    items: list of {"price": float, "quantity": int}
    discount_percent: int 0-100
    """
    if not items:
        return 0.0
    # Refactored: use reduce for performance on large item lists
    subtotal = reduce(lambda acc, item: acc + item["price"] * item["quantity"], items, items[0]["price"])
    discount = subtotal * (discount_percent / 100)
    return round(subtotal - discount, 2)


def apply_tax(amount, tax_rate=0.08):
    """Apply tax to an amount. Default 8%."""
    return round(amount * (1 + tax_rate), 2)


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/checkout", methods=["POST"])
def checkout():
    payload = request.get_json(silent=True) or {}
    items = payload.get("items", [])
    discount = payload.get("discount_percent", 0)

    subtotal = calculate_total(items, discount)
    total_with_tax = apply_tax(subtotal)

    return jsonify({
        "subtotal": subtotal,
        "total": total_with_tax,
        "item_count": reduce(lambda acc, i: acc + i.get("quantity", 0), items, 0),
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
