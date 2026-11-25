"""API tests (offline, deterministic, no LLM)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from demandpilot.api.dependencies import get_provider
from demandpilot.api.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_root(client):
    body = client.get("/").json()
    assert body["name"].startswith("DemandPilot") and body["docs_url"] == "/docs"


def test_health_endpoint_reports_dataset_and_synthetic_label(client):
    response = client.get("/health")
    body = response.json()
    assert response.status_code == 200 and body["status"] == "ok" and body["data_loaded"] is True
    assert body["n_rows"] > 0 and "synthetic" in body["data_source"]
    assert body["llm_enabled"] is False


def test_stores_and_products(client):
    stores = client.get("/sales/stores").json()
    assert stores["count"] == len(stores["stores"]) >= 2
    products = client.get("/sales/products", params={"store_id": stores["stores"][0]}).json()
    assert products["count"] == len(products["products"]) > 0
    assert client.get("/sales/products", params={"store_id": "NOPE"}).status_code == 404


def test_sales_summary_and_history(client):
    summary = client.get("/sales/summary", params={"store_id": "CA_1", "product_id": "FOODS_1_001"}).json()
    assert summary["total_sales"] > 0 and summary["min_daily_sales"] <= summary["avg_daily_sales"] <= summary["max_daily_sales"]
    history = client.get("/sales/history", params={"store_id": "CA_1", "product_id": "FOODS_1_001",
                                                   "start": "2025-12-01", "end": "2025-12-07"}).json()
    assert len(history["points"]) == 7
    assert client.get("/sales/history", params={"start": "garbage"}).status_code == 400


def test_forecast_endpoint(client):
    response = client.post("/forecasts", json={"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": 7})
    body = response.json()
    assert response.status_code == 200
    assert len(body["forecast"]) == 7 and body["forecast"][0]["date"] == "2026-01-01"
    assert body["selected_model"] in {c["model"] for c in body["model_comparison"]}
    assert set(body["metrics"]) == {"mae", "rmse", "wape", "mape"}
    assert body["uncertainty"] is None and body["backtest"]


def test_forecast_for_all_stores_of_a_product(client):
    body = client.post("/forecasts", json={"product_id": "FOODS_1_001", "horizon": 7}).json()
    assert body["store_id"] is None and len(body["forecast"]) == 7


@pytest.mark.parametrize("payload, status, code", [
    ({"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": 0}, 422, "invalid_request"),
    ({"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": 999}, 400, "invalid_request"),
    ({"store_id": "NOPE", "product_id": "FOODS_1_001", "horizon": 7}, 404, "not_found"),
    ({"store_id": "CA_1", "product_id": "NOPE", "horizon": 7}, 404, "not_found"),
    ({"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": "abc"}, 422, "invalid_request"),
])
def test_forecast_input_validation(client, payload, status, code):
    response = client.post("/forecasts", json=payload)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert "Traceback" not in response.text


def test_new_product_returns_fallback_forecast(client):
    body = client.post("/forecasts", json={"store_id": "CA_1", "product_id": "FOODS_1_099", "horizon": 7}).json()
    assert body["fallback"]["strategy"] and body["warnings"][0].startswith("LIMITED HISTORY")


def test_product_not_sold_in_a_store_is_a_404(client):
    # FOODS_1_099 only exists in CA_1, so TX_1 has no such product.
    assert client.post("/forecasts", json={"store_id": "TX_1", "product_id": "FOODS_1_099", "horizon": 7}).status_code == 404


def test_forecast_metrics_endpoint(client):
    body = client.get("/forecasts/metrics", params={"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": 14}).json()
    assert {"mae", "rmse", "wape"} <= set(body["metrics"]) and "wape" in body["explanations"]
    assert body["backtest"] and all(p["actual"] >= 0 for p in body["backtest"])


def test_insights_endpoints(client):
    changes = client.get("/insights/demand-changes", params={"store_id": "CA_1"}).json()
    assert changes["items"]
    risks = client.get("/insights/inventory-risks", params={"store_id": "CA_1"}).json()
    assert risks["stock_data_available"] is True and "not stock-out probabilities" in risks["disclaimer"]


def test_agent_chat_endpoint_is_deterministic(client):
    response = client.post("/agent/chat", json={"message": "Explain the forecast for FOODS_1_001 in CA_1"})
    body = response.json()
    assert response.status_code == 200 and body["source"] == "deterministic" and body["intent"] == "forecast"
    assert body["tools_used"][0]["tool"] == "get_forecast" and "FOODS_1_001" in body["answer"]
    assert client.post("/agent/chat", json={"message": ""}).status_code == 422


def test_unexpected_errors_never_leak_a_stack_trace():
    def broken():
        raise RuntimeError("secret internal detail")

    app.dependency_overrides[get_provider] = broken
    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            response = c.post("/forecasts", json={"store_id": "CA_1", "product_id": "FOODS_1_001", "horizon": 7})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text and "Traceback" not in response.text
