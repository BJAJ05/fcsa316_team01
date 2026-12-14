"""Make one bounded request to the configured Gemini model."""

import asyncio
import json

import httpx
from pydantic import ValidationError

from .schemas import QuestionDrafts, question_schema

BASE_URL = "https://generativelanguage.googleapis.com"
MAX_PROVIDER_BYTES = 64 * 1024


class GenerationError(Exception):
    def __init__(self, status, code, retry_after=None):
        super().__init__(code)
        self.status = status
        self.code = code
        self.retry_after = retry_after


def retry_after(response):
    value = response.headers.get("Retry-After", "")
    if value.isascii() and value.isdigit() and len(value) <= 5:
        return min(86400, max(1, int(value)))
    return 60


def _generation_body(request):
    config = {"maxOutputTokens": 512}
    if request.response_format == "json":
        config.update(
            maxOutputTokens=4096,
            responseMimeType="application/json",
            responseJsonSchema=question_schema(),
        )
    return {
        "contents": [{"role": "user", "parts": [{"text": request.prompt}]}],
        "generationConfig": config,
    }


async def _provider_response(client, settings, request):
    async with client.stream(
        "POST",
        f"/v1beta/models/{settings.model}:generateContent",
        headers={"x-goog-api-key": settings.api_key.get_secret_value()},
        json=_generation_body(request),
    ) as response:
        if response.status_code == 429:
            raise GenerationError(429, "rate_limited", retry_after(response))
        if not response.is_success:
            raise GenerationError(503, "provider_unavailable")
        body = bytearray()
        async for chunk in response.aiter_bytes():
            if len(body) + len(chunk) > MAX_PROVIDER_BYTES:
                raise GenerationError(502, "invalid_response")
            body.extend(chunk)
        return bytes(body)


def _candidate_text(payload):
    try:
        data = json.loads(payload)
        if data.get("promptFeedback", {}).get("blockReason"):
            raise GenerationError(502, "invalid_response")
        candidate, = data["candidates"]
        if candidate["finishReason"] != "STOP":
            raise GenerationError(502, "invalid_response")
        parts = candidate["content"]["parts"]
        text = "".join(part["text"] for part in parts if not part.get("thought")).strip()
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise GenerationError(502, "invalid_response") from None
    if not text:
        raise GenerationError(502, "invalid_response")
    return text


async def generate(client, settings, request):
    try:
        async with asyncio.timeout(settings.timeout):
            payload = await _provider_response(client, settings, request)
    except (TimeoutError, httpx.TimeoutException):
        raise GenerationError(504, "timeout") from None
    except httpx.RequestError:
        raise GenerationError(503, "provider_unavailable") from None
    text = _candidate_text(payload)
    if request.response_format == "json":
        try:
            text = QuestionDrafts.model_validate_json(text).model_dump_json()
        except ValidationError:
            raise GenerationError(502, "invalid_response") from None
    return {"text": text, "model": settings.model}
