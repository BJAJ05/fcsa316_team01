"""Internal FastAPI application. Django is its only application client."""

import json
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .config import Settings
from .gemini import BASE_URL, GenerationError, generate
from .rate_limit import RateLimiter
from .schemas import GenerateRequest


def _error(status, code, retry_after=None):
    messages = {
        400: "Invalid generation request.",
        413: "Generation request is too large.",
    }
    return JSONResponse(
        {"error": {"code": code, "message": messages.get(status, "AI service is temporarily unavailable.")}},
        status_code=status,
        headers={"Retry-After": str(retry_after)} if retry_after is not None else None,
    )


async def _read_generation_request(request, max_prompt_length):
    # JSON can represent a single Unicode character as two six-byte escape sequences.
    body_limit = max_prompt_length * 12 + 512
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > body_limit:
            raise GenerationError(413, "request_too_large")
        raw.extend(chunk)
    data = json.loads(raw)
    if isinstance(data, dict) and isinstance(data.get("prompt"), str):
        if len(data["prompt"]) > max_prompt_length:
            raise GenerationError(413, "request_too_large")
    return GenerateRequest.model_validate(data)


def create_app(config=None, transport=None):
    @asynccontextmanager
    async def lifespan(application):
        settings = config if config is not None else Settings.from_env()
        application.state.settings = settings
        if not settings or not settings.api_key.get_secret_value():
            yield
            return
        application.state.limiter = RateLimiter(settings)
        async with httpx.AsyncClient(
            base_url=BASE_URL, timeout=httpx.Timeout(settings.timeout, connect=3),
            transport=transport, trust_env=False,
            limits=httpx.Limits(
                max_connections=settings.max_concurrent,
                max_keepalive_connections=settings.max_concurrent,
            ),
        ) as client:
            application.state.client = client
            yield

    application = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @application.get("/healthz")
    async def health():
        return {"status": "ok"}

    @application.get("/readyz")
    async def readiness():
        if not hasattr(application.state, "client"):
            return _error(503, "not_configured")
        return {"status": "ready"}

    @application.post("/generate")
    async def generate_response(request: Request):
        if not hasattr(application.state, "client"):
            return _error(503, "not_configured")
        settings = application.state.settings
        limiter = application.state.limiter
        try:
            payload = await _read_generation_request(request, settings.max_prompt_length)
            wait = limiter.try_acquire()
            if wait is not None:
                return _error(429, "rate_limited", wait)
            try:
                return await generate(application.state.client, settings, payload)
            finally:
                limiter.release()
        except (ValidationError, ValueError, RecursionError):
            return _error(400, "invalid_request")
        except GenerationError as error:
            return _error(error.status, error.code, error.retry_after)

    return application


app = create_app()
