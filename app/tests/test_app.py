import pytest

from app import create_app


@pytest.fixture()
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_health_and_ready(client):
    assert client.get("/health").json == {"status": "ok"}
    assert client.get("/ready").status_code == 200


def test_create_and_get_order(client):
    resp = client.post("/api/orders", json={"item": "keyboard", "quantity": 2})
    assert resp.status_code == 201
    order_id = resp.json["id"]
    assert client.get(f"/api/orders/{order_id}").json["item"] == "keyboard"


def test_validation_error(client):
    assert client.post("/api/orders", json={"quantity": 0}).status_code == 400


def test_unknown_order_is_404(client):
    assert client.get("/api/orders/does-not-exist").status_code == 404


def test_metrics_exposed(client):
    client.get("/health")
    body = client.get("/metrics").data.decode()
    assert "http_requests_total" in body
    assert "http_request_duration_seconds_bucket" in body


def test_chaos_injects_errors(client):
    client.post("/admin/chaos", json={"error_rate": 1.0})
    assert client.get("/api/orders").status_code == 500
    client.post("/admin/chaos", json={"error_rate": 0})
    assert client.get("/api/orders").status_code == 200


def test_request_id_propagated(client):
    resp = client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert resp.headers["X-Request-ID"] == "abc-123"
