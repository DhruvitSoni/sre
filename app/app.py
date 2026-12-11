"""Orders API - a small Flask service instrumented for SRE work.

Exposes Prometheus metrics (RED method: Rate, Errors, Duration), structured
JSON logs, health/readiness probes and a chaos endpoint that injects errors
and latency so you can watch alerts fire and SLO budgets burn.
"""
import json
import logging
import os
import random
import sys
import threading
import time
import uuid

from flask import Flask, Response, g, jsonify, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
)

APP_VERSION = os.getenv("APP_VERSION", "dev")
CHAOS_ENABLED = os.getenv("CHAOS_ENABLED", "true").lower() == "true"


# ---------- Structured JSON logging (shipped to Loki by Grafana Alloy) ----------
class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "msg": record.getMessage(),
            "logger": record.name,
        }
        payload.update(getattr(record, "extra_fields", {}))
        return json.dumps(payload)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
log = logging.getLogger("orders-api")
log.setLevel(os.getenv("LOG_LEVEL", "INFO"))
log.addHandler(handler)
log.propagate = False


# ---------- Prometheus metrics ----------
REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
IN_PROGRESS = Gauge("http_requests_in_progress", "In-flight HTTP requests")
ORDERS_CREATED = Counter("orders_created_total", "Orders successfully created")
CHAOS_ERROR_RATE = Gauge("chaos_error_rate", "Injected error probability (0-1)")
CHAOS_LATENCY = Gauge("chaos_latency_seconds", "Injected extra latency in seconds")
BUILD_INFO = Info("app_build", "Build information")
BUILD_INFO.info({"version": APP_VERSION})


class ChaosState:
    """Thread-safe runtime fault injection settings."""

    def __init__(self):
        self._lock = threading.Lock()
        self.error_rate = float(os.getenv("ERROR_RATE", "0.0"))
        self.latency_ms = int(os.getenv("EXTRA_LATENCY_MS", "0"))
        self._publish()

    def update(self, error_rate=None, latency_ms=None):
        with self._lock:
            if error_rate is not None:
                self.error_rate = max(0.0, min(1.0, float(error_rate)))
            if latency_ms is not None:
                self.latency_ms = max(0, int(latency_ms))
            self._publish()

    def _publish(self):
        CHAOS_ERROR_RATE.set(self.error_rate)
        CHAOS_LATENCY.set(self.latency_ms / 1000)


def create_app():
    app = Flask(__name__)
    chaos = ChaosState()
    orders = {}
    app.config["chaos"] = chaos

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()
        g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        IN_PROGRESS.inc()

    @app.after_request
    def record_metrics(response):
        IN_PROGRESS.dec()
        # Use the route template (e.g. /api/orders/<order_id>) to keep label cardinality low
        path = request.url_rule.rule if request.url_rule else "unmatched"
        if path != "/metrics":
            elapsed = time.perf_counter() - g.start
            REQUESTS.labels(request.method, path, str(response.status_code)).inc()
            LATENCY.labels(request.method, path).observe(elapsed)
            log.info(
                "request",
                extra={
                    "extra_fields": {
                        "request_id": g.request_id,
                        "method": request.method,
                        "path": path,
                        "status": response.status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                },
            )
        response.headers["X-Request-ID"] = g.request_id
        return response

    def maybe_inject_fault():
        if chaos.latency_ms:
            time.sleep(chaos.latency_ms / 1000 * random.uniform(0.5, 1.5))
        if chaos.error_rate and random.random() < chaos.error_rate:
            return jsonify(error="injected failure"), 500
        return None

    @app.get("/")
    def index():
        return jsonify(service="orders-api", version=APP_VERSION)

    @app.get("/health")
    def health():
        """Liveness: the process is up."""
        return jsonify(status="ok")

    @app.get("/ready")
    def ready():
        """Readiness: the service can take traffic."""
        return jsonify(status="ready")

    @app.get("/api/orders")
    def list_orders():
        fault = maybe_inject_fault()
        if fault:
            return fault
        return jsonify(orders=list(orders.values()))

    @app.post("/api/orders")
    def create_order():
        fault = maybe_inject_fault()
        if fault:
            return fault
        body = request.get_json(silent=True) or {}
        item = body.get("item")
        qty = body.get("quantity", 1)
        if not item or not isinstance(qty, int) or qty < 1:
            return jsonify(error="item (string) and quantity (int >= 1) are required"), 400
        order = {"id": str(uuid.uuid4()), "item": item, "quantity": qty}
        orders[order["id"]] = order
        ORDERS_CREATED.inc()
        return jsonify(order), 201

    @app.get("/api/orders/<order_id>")
    def get_order(order_id):
        fault = maybe_inject_fault()
        if fault:
            return fault
        order = orders.get(order_id)
        if not order:
            return jsonify(error="not found"), 404
        return jsonify(order)

    @app.route("/admin/chaos", methods=["GET", "POST"])
    def chaos_control():
        if not CHAOS_ENABLED:
            return jsonify(error="chaos disabled"), 403
        if request.method == "POST":
            body = request.get_json(silent=True) or {}
            chaos.update(body.get("error_rate"), body.get("latency_ms"))
            log.warning(
                "chaos updated",
                extra={"extra_fields": {"error_rate": chaos.error_rate, "latency_ms": chaos.latency_ms}},
            )
        return jsonify(error_rate=chaos.error_rate, latency_ms=chaos.latency_ms)

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
