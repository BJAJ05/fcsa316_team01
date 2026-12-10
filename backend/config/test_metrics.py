"""Tests for the Prometheus metrics (Lab 13, config/metrics.py)."""

import pytest
from prometheus_client import REGISTRY

from config.metrics import METRICS_PATH

pytestmark = pytest.mark.django_db

HEALTH_ROUTE = "api/health/"


def requests_count(method, route, status):
    """The current value of lms_http_requests_total for these labels (0 if never seen)."""
    value = REGISTRY.get_sample_value(
        "lms_http_requests_total", {"method": method, "route": route, "status": status}
    )
    return value or 0


def latency_count(method, route):
    """How many requests the response-time histogram has recorded for these labels."""
    value = REGISTRY.get_sample_value(
        "lms_http_request_duration_seconds_count", {"method": method, "route": route}
    )
    return value or 0


def test_requests_are_counted_and_timed_by_route(client):
    before = requests_count("GET", HEALTH_ROUTE, "200")
    timed_before = latency_count("GET", HEALTH_ROUTE)

    client.get("/api/health/")
    client.get("/api/health/")

    assert requests_count("GET", HEALTH_ROUTE, "200") == before + 2
    assert latency_count("GET", HEALTH_ROUTE) == timed_before + 2


def test_route_is_the_url_pattern_not_the_real_path(client):
    route = "api/submissions/<int:submission_id>/"
    before = requests_count("GET", route, "401")

    client.get("/api/submissions/7/")
    client.get("/api/submissions/8/")

    assert requests_count("GET", route, "401") == before + 2


def test_unknown_paths_share_one_label(client):
    before = requests_count("GET", "unmatched", "404")

    client.get("/no-such-page/")
    client.get("/another/missing/page")

    assert requests_count("GET", "unmatched", "404") == before + 2


def test_metrics_endpoint_returns_prometheus_text_and_is_not_counted(client):
    client.get("/api/health/")
    before = requests_count("GET", "metrics", "200")

    response = client.get(METRICS_PATH)

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    body = response.content.decode()
    assert "# TYPE lms_http_requests_total counter" in body
    assert 'lms_http_requests_total{method="GET",route="api/health/",status="200"}' in body
    assert "lms_http_request_duration_seconds_bucket" in body
    assert requests_count("GET", "metrics", "200") == before == 0


def test_metrics_in_multiprocess_mode_reads_the_shared_folder(client, monkeypatch, tmp_path):
    monkeypatch.setenv("PROMETHEUS_MULTIPROC_DIR", str(tmp_path))

    response = client.get(METRICS_PATH)

    # Nothing was written to the empty folder, so there are no samples, but it works.
    assert response.status_code == 200
    assert "lms_http_requests_total{" not in response.content.decode()
