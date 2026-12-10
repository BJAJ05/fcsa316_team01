"""
Prometheus metrics (Lab 13): every API request is counted and timed, and GET /metrics
returns the numbers in Prometheus' text format for Prometheus to scrape.

    lms_http_requests_total{method, route, status}       counter: number of requests
    lms_http_request_duration_seconds{method, route}     histogram: response time

`route` is the URL pattern (e.g. "api/submissions/<int:submission_id>/"), not the real path,
so the number of label values stays small. Unknown paths share the route "unmatched".

Gunicorn runs several worker processes, each with its own memory. When
PROMETHEUS_MULTIPROC_DIR is set (entrypoint.sh does it in the container), each worker writes
its numbers to files in that folder and /metrics adds them up; without it (runserver, tests)
the numbers stay in memory.
"""

import os
import time

from django.http import HttpResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    REGISTRY,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
    multiprocess,
)

METRICS_PATH = "/metrics"

REQUESTS = Counter(
    "lms_http_requests",
    "HTTP requests handled by the Django API.",
    ["method", "route", "status"],
)
LATENCY = Histogram(
    "lms_http_request_duration_seconds",
    "Time the Django API took to answer a request.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)


def _route(request):
    """The URL pattern that handled the request, or "unmatched" (404 for an unknown path)."""
    match = getattr(request, "resolver_match", None)
    return match.route if match is not None else "unmatched"


def prometheus_middleware(get_response):
    """
    Django middleware: counts and times every request except /metrics itself (Prometheus
    asks every 5 s, which would drown out the real traffic).
    """

    def middleware(request):
        if request.path == METRICS_PATH:
            return get_response(request)
        start = time.perf_counter()
        response = get_response(request)
        duration = time.perf_counter() - start
        route = _route(request)
        REQUESTS.labels(request.method, route, str(response.status_code)).inc()
        LATENCY.labels(request.method, route).observe(duration)
        return response

    return middleware


def metrics_view(request):  # pylint: disable=unused-argument
    """
    GET /metrics in Prometheus' text format. Not under /api/: nginx does not forward it, so
    only Prometheus inside the Docker network reaches it, not the public site.
    """
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
    else:
        registry = REGISTRY
    return HttpResponse(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)
