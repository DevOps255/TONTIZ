import time

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "HTTP requests", ["route", "status"])
LATENCY = Histogram("http_request_seconds", "Request duration", ["route"])
PAYMENTS = Counter("tontine_payments_total", "Payments recorded", ["method"])
PAYOUTS = Counter("tontine_payouts_total", "Payouts confirmed")
LOGIN_FAILURES = Counter("tontine_login_failures_total", "Rejected logins")

def instrument(app: FastAPI) -> None:
    @app.middleware("http")
    async def measure(request: Request, call_next):
        start, status = time.perf_counter(), 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            # Label with the route template, never the raw URL, to bound cardinality
            route = getattr(request.scope.get("route"), "path", "unmatched")
            REQUESTS.labels(route, status).inc()
            LATENCY.labels(route).observe(time.perf_counter() - start)

    # Outside /api, so the Next.js proxy never exposes it publicly
    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
