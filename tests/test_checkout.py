"""Tests for the checkout service."""
import pytest
from app.checkout import app, calculate_total, apply_tax


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_calculate_total_empty():
    assert calculate_total([]) == 0.0


def test_calculate_total_single_item():
    items = [{"price": 10.0, "quantity": 2}]
    assert calculate_total(items) == 20.0


def test_calculate_total_with_discount():
    items = [{"price": 100.0, "quantity": 1}]
    assert calculate_total(items, discount_percent=10) == 90.0


def test_apply_tax_default():
    assert apply_tax(100.0) == 108.0


def test_apply_tax_custom():
    assert apply_tax(100.0, tax_rate=0.10) == 110.0


def test_checkout_flow(client):
    """End-to-end checkout test — Scenario 1 breaks this one."""
    payload = {
        "items": [
            {"price": 10.0, "quantity": 2},
            {"price": 5.0, "quantity": 4},
        ],
        "discount_percent": 0,
    }
    resp = client.post("/checkout", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["subtotal"] == 40.0
    assert data["total"] == 43.2
    assert data["item_count"] == 6


def test_checkout_with_discount(client):
    payload = {
        "items": [{"price": 100.0, "quantity": 1}],
        "discount_percent": 20,
    }
    resp = client.post("/checkout", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["subtotal"] == 80.0


def test_flaky_timing():
    """Intentionally flaky: race-condition-style timing assertion.
    Fails when the random jitter exceeds a threshold. ~30% failure rate.
    """
    import time, random
    start = time.time()
    time.sleep(random.uniform(0.05, 0.25))
    elapsed = time.time() - start
    assert elapsed < 0.15, f"operation took {elapsed:.3f}s, expected <0.15s"
