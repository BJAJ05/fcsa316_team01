"""Transport and response validation for the internal generation endpoint."""

import json
from urllib.parse import urlsplit

import httpx
from django.conf import settings

MAX_RESPONSE_BYTES = 64 * 1024
STATUS_CODES = {413, 429, 502, 503, 504}


class GenerationFailed(Exception):
    """A sanitized failure of the optional AI service."""

    def __init__(self, status=502, retry_after=None):
        super().__init__(status)
        self.status = status
        self.retry_after = retry_after


def _configuration():
    """Fail only the AI action when its runtime configuration is missing or invalid."""
    url = settings.LLM_ENDPOINT_URL
    if not settings.LLM_ENABLED:
        raise GenerationFailed(503)
    try:
        parsed = urlsplit(url)
        timeout = float(settings.LLM_TIMEOUT_SECONDS)
    except (TypeError, ValueError):
        raise GenerationFailed(503) from None
    if parsed.scheme not in ("http", "https") or not parsed.hostname or not 20 < timeout <= 26:
        raise GenerationFailed(503)
    if parsed.username is not None or parsed.query or parsed.fragment:
        raise GenerationFailed(503)
    return url, timeout


def ensure_enabled():
    """Check feature availability without making a provider call."""
    _configuration()


def _response_text(response):
    if not response.is_success:
        status = response.status_code
        if status == 400:
            status = 502
        elif status not in STATUS_CODES:
            status = 503
        retry_after = response.headers.get("Retry-After", "")
        retry_after = (
            min(86400, max(1, int(retry_after)))
            if status == 429 and retry_after.isascii() and retry_after.isdigit()
            and len(retry_after) <= 5 else None
        )
        raise GenerationFailed(status, retry_after)

    body = bytearray()
    for chunk in response.iter_bytes():
        if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
            raise GenerationFailed()
        body.extend(chunk)
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise GenerationFailed()
    text, model = payload.get("text"), payload.get("model")
    if not isinstance(text, str) or not text.strip():
        raise GenerationFailed()
    if not isinstance(model, str) or not model.strip():
        raise GenerationFailed()
    return text.strip()


def generate(purpose, prompt, response_format):
    """Request a single generation using server-generated context."""
    url, timeout = _configuration()
    try:
        with httpx.stream(
            "POST",
            url,
            json={"purpose": purpose, "prompt": prompt, "response_format": response_format},
            timeout=httpx.Timeout(timeout, connect=2),
            trust_env=False,
        ) as response:
            return _response_text(response)
    except httpx.TimeoutException:
        raise GenerationFailed(504) from None
    except (httpx.RequestError, httpx.InvalidURL):
        raise GenerationFailed(503) from None
    except (ValueError, RecursionError):
        raise GenerationFailed() from None
