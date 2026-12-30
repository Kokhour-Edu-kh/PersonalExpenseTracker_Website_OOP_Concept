"""Stage 5 & 8 verification tests: Flask HTML pages and JSON REST API endpoints."""

import pytest

from app import create_app
from config import TestingConfig


@pytest.fixture
def client():
    app = create_app(TestingConfig)
    with app.test_client() as test_client:
        yield test_client
    app.extensions["db"].close()


def test_all_html_pages_render_cleanly(client):
    for route in ("/", "/transactions", "/budgets", "/analytics", "/categories", "/settings"):
        resp = client.get(route)
        assert resp.status_code == 200, f"Route {route} failed with {resp.status_code}"
        assert b"Finora" in resp.data


def test_api_404_returns_json(client):
    resp = client.get("/api/transactions/99999")
    assert resp.status_code == 404
    assert resp.get_json()["ok"] is False

    missing_page = client.get("/does-not-exist")
    assert missing_page.status_code == 404
    assert b"Page not found" in missing_page.data


def test_full_api_transaction_budget_csv_workflow(client):
    # 1. Fetch categories
    cat_resp = client.get("/api/categories?type=expense")
    assert cat_resp.status_code == 200
    food_cat = next(c for c in cat_resp.get_json()["categories"] if c["name"] == "Food & Dining")

    # 2. Create transaction
    create_resp = client.post(
        "/api/transactions",
        json={
            "category_id": food_cat["id"],
            "type": "expense",
            "amount": "45.50",
            "description": "Bistro Lunch",
            "transaction_date": "2026-12-15",
            "payment_method": "card",
            "notes": "Client meeting",
        },
    )
    assert create_resp.status_code == 201
    tx_id = create_resp.get_json()["transaction"]["id"]

    # 3. Search filter
    list_resp = client.get("/api/transactions?search=Bistro")
    assert list_resp.status_code == 200
    assert list_resp.get_json()["count"] == 1

    # 4. Update transaction
    update_resp = client.put(
        f"/api/transactions/{tx_id}",
        json={
            "category_id": food_cat["id"],
            "type": "expense",
            "amount": "50.00",
            "description": "Bistro Lunch Updated",
            "transaction_date": "2026-12-15",
            "payment_method": "cash",
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.get_json()["transaction"]["amount_cents"] == 5000

    # 5. CSV export
    csv_resp = client.get("/api/transactions/export?search=Bistro")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert b"Bistro Lunch Updated" in csv_resp.data

    # 6. Budget & dashboard integration
    budget_resp = client.post(
        "/api/budgets",
        json={"category_id": food_cat["id"], "year": 2026, "month": 12, "limit_amount": "100.00"},
    )
    assert budget_resp.status_code == 201
    assert budget_resp.get_json()["budget"]["utilization_pct"] == 50.0

    dash_resp = client.get("/api/dashboard?year=2026&month=12")
    assert dash_resp.status_code == 200
    assert dash_resp.get_json()["summary"]["expense_cents"] == 5000

    # 7. Delete transaction
    del_resp = client.delete(f"/api/transactions/{tx_id}")
    assert del_resp.status_code == 200
    assert del_resp.get_json()["deleted_id"] == tx_id


def test_api_sample_data_analytics_and_settings(client):
    sample_resp = client.post("/api/settings/sample-data")
    assert sample_resp.status_code == 201

    analytics_resp = client.get("/api/analytics?months=6")
    assert analytics_resp.status_code == 200
    data = analytics_resp.get_json()
    assert len(data["cashflow"]) == 6
    assert len(data["expense_breakdown"]) > 0

    settings_resp = client.put(
        "/api/settings",
        json={"currency": "GBP", "theme": "dark", "monthly_budget_alert_pct": 85},
    )
    assert settings_resp.status_code == 200
    assert settings_resp.get_json()["settings"]["currency_symbol"] == "£"
