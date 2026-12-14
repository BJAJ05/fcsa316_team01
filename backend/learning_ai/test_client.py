"""Test the internal HTTP contract without networking or provider credentials."""

import json
from contextlib import contextmanager
from unittest.mock import patch

import httpx
import pytest
from django.test import override_settings

from .client import GenerationFailed, generate

CONFIG = {
    "LLM_ENABLED": True,
    "LLM_ENDPOINT_URL": "http://llm-endpoint:8080/generate",
    "LLM_TIMEOUT_SECONDS": 24,
}


@contextmanager
def _gateway(handler):
    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        def stream(method, url, *, trust_env, **options):
            assert not trust_env
            return http.stream(method, url, **options)

        with patch("learning_ai.client.httpx.stream", side_effect=stream) as transport:
            yield transport


@override_settings(**CONFIG)
def test_generation_sends_only_the_internal_contract():
    """Send one server-authored request, with no account fields or provider credentials."""
    def respond(request):
        assert str(request.url) == CONFIG["LLM_ENDPOINT_URL"]
        assert "x-goog-api-key" not in request.headers
        assert json.loads(request.content) == {
            "purpose": "explanation", "prompt": "educational context", "response_format": "text"
        }
        return httpx.Response(200, json={"text": " Тайлбар ", "model": "gemini-test"})

    with _gateway(respond) as transport:
        assert generate("explanation", "educational context", "text") == "Тайлбар"
    transport.assert_called_once()


@pytest.mark.parametrize(("response", "expected", "retry_after"), [
    (httpx.Response(429, headers={"Retry-After": "12"}, text="private"), 429, 12),
    (httpx.Response(503, text="private"), 503, None),
    (httpx.Response(200, json={"text": "", "model": "gemini-test"}), 502, None),
    (httpx.Response(200, text="private"), 502, None),
])
@override_settings(**CONFIG)
def test_sanitizes_gateway_failures(response, expected, retry_after):
    """Translate gateway failures without returning its body."""
    with _gateway(lambda _: response), pytest.raises(GenerationFailed) as error:
        generate("explanation", "educational context", "text")
    assert error.value.status == expected
    assert error.value.retry_after == retry_after
    assert "private" not in str(error.value)


@override_settings(**CONFIG)
def test_maps_transport_timeout():
    """Surface a timeout as an optional feature error."""
    with patch("learning_ai.client.httpx.stream", side_effect=httpx.ReadTimeout("timeout")):
        with pytest.raises(GenerationFailed) as error:
            generate("explanation", "educational context", "text")
    assert error.value.status == 504
