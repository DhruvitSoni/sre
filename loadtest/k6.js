// k6 load test with SLO-style thresholds: the run fails if the SLO is missed.
import http from "k6/http";
import { check, sleep } from "k6";

const BASE = __ENV.BASE_URL || "http://localhost:8000";

export const options = {
  stages: [
    { duration: "1m", target: 20 },
    { duration: "3m", target: 20 },
    { duration: "1m", target: 0 },
  ],
  thresholds: {
    http_req_failed: ["rate<0.005"], // 99.5% success
    http_req_duration: ["p(95)<500"], // p95 under 500ms
  },
};

export default function () {
  const created = http.post(
    `${BASE}/api/orders`,
    JSON.stringify({ item: "laptop", quantity: 1 }),
    { headers: { "Content-Type": "application/json" } }
  );
  check(created, { "created 201": (r) => r.status === 201 });

  if (created.status === 201) {
    const res = http.get(`${BASE}/api/orders/${created.json("id")}`);
    check(res, { "fetched 200": (r) => r.status === 200 });
  }

  http.get(`${BASE}/api/orders`);
  sleep(0.5);
}
