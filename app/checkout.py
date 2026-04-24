"""Minimal checkout service for CI/CD demo."""
from flask import Flask, jsonify, request

app = Flask(__name__)


def calculate_total(items, discount_percent=0):
    """Calculate order total with optional discount.

    items: list of {"price": float, "quantity": int}
    discount_percent: int 0-100
    """
    if not items:
        return 0.0
    # BUG: should be price * quantity, not price + quantity
    subtotal = sum(item["price"] + item["quantity"] for item in items)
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

    total = calculate_total(items, discount)
    total_with_tax = apply_tax(total)

    return jsonify({
        "subtotal": total,
        "total": total_with_tax,
        "item_count": sum(i.get("quantity", 0) for i in items),
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
