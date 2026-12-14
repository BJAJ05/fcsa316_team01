"""Exercise the FastAPI contract with an in-memory Gemini transport."""

import asyncio
import json
import os
import unittest
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx

from app.config import Settings
from app.main import create_app

TEXT_REQUEST = {"purpose": "explanation", "prompt": "Сургалтын тайлбар", "response_format": "text"}
JSON_REQUEST = {**TEXT_REQUEST, "purpose": "question_variations", "response_format": "json"}


def candidate(text, finish="STOP"):
    return {"candidates": [{"finishReason": finish, "content": {"parts": [{"text": text}]}}]}


@asynccontextmanager
async def app_client(app):
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


def client_for(handler, **options):
    settings = Settings(api_key="synthetic-test-key", **options)
    return app_client(create_app(settings, httpx.MockTransport(handler)))


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_and_text_generation(self):
        calls = []

        def provider(request):
            calls.append(request)
            self.assertEqual(request.url.host, "generativelanguage.googleapis.com")
            self.assertEqual(request.url.path, "/v1beta/models/gemini-test:generateContent")
            self.assertEqual(request.headers["x-goog-api-key"], "synthetic-test-key")
            self.assertFalse(request.url.query)
            body = json.loads(request.content)
            self.assertEqual(body["contents"][0]["parts"], [{"text": TEXT_REQUEST["prompt"]}])
            self.assertEqual(body["generationConfig"], {"maxOutputTokens": 512})
            return httpx.Response(200, json=candidate("Сайн тайлбар"))

        async with client_for(provider, model="gemini-test") as client:
            self.assertEqual((await client.get("/healthz")).status_code, 200)
            self.assertEqual((await client.get("/readyz")).status_code, 200)
            self.assertEqual(len(calls), 0)
            response = await client.post("/generate", json=TEXT_REQUEST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"text": "Сайн тайлбар", "model": "gemini-test"})
        self.assertEqual(len(calls), 1)

    async def test_structured_output(self):
        draft = {"kind": "fill_in", "text": "2 + 2 = ?", "points": 1, "correct_answer": "4"}

        def provider(request):
            config = json.loads(request.content)["generationConfig"]
            self.assertEqual(config["responseMimeType"], "application/json")
            self.assertEqual(config["responseJsonSchema"]["required"], ["questions"])
            self.assertEqual(len(config["responseJsonSchema"]["properties"]["questions"]
                                 ["items"]["anyOf"]), 2)
            return httpx.Response(200, json=candidate(json.dumps({"questions": [draft]})))

        async with client_for(provider) as client:
            response = await client.post("/generate", json=JSON_REQUEST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.json()["text"]), {"questions": [draft]})

    async def test_missing_and_invalid_configuration(self):
        for environment in ({}, {"GEMINI_API_KEY": "test", "GEMINI_TIMEOUT_SECONDS": "invalid"}):
            with self.subTest(environment=environment), patch.dict(os.environ, environment, clear=True):
                async with app_client(create_app()) as client:
                    self.assertEqual((await client.get("/healthz")).status_code, 200)
                    self.assertEqual((await client.get("/readyz")).status_code, 503)
                    response = await client.post("/generate", json=TEXT_REQUEST)
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json()["error"]["code"], "not_configured")

    async def test_input_validation_and_size_limits(self):
        def provider(_):
            self.fail("Invalid input must be rejected before calling the provider")

        async with client_for(provider, max_prompt_length=30) as client:
            for payload in (
                {}, {**TEXT_REQUEST, "prompt": "  "}, {**TEXT_REQUEST, "purpose": "other"},
                {**TEXT_REQUEST, "response_format": "xml"}, {**TEXT_REQUEST, "response_format": "json"},
                {**TEXT_REQUEST, "model": "paid-model"}, {**TEXT_REQUEST, "tools": []},
            ):
                with self.subTest(payload=payload):
                    self.assertEqual((await client.post("/generate", json=payload)).status_code, 400)
            self.assertEqual((await client.post("/generate", content=b"{")).status_code, 400)
            overlong = {**TEXT_REQUEST, "prompt": "а" * 31}
            self.assertEqual((await client.post("/generate", json=overlong)).status_code, 413)
            # No Content-Length: the actual request chunks must still be bounded.
            async def chunks():
                yield b" " * 600
                yield b" " * 600

            response = await client.post("/generate", content=chunks())
            self.assertEqual(response.status_code, 413)

    async def test_minute_and_day_quotas(self):
        for limit, wait in (("requests_per_minute", "60"), ("requests_per_day", "86400")):
            with self.subTest(limit=limit):
                calls = []

                def provider(request):
                    calls.append(request)
                    return httpx.Response(200, json=candidate("Тайлбар"))

                async with client_for(provider, **{limit: 1}) as client:
                    with patch("app.rate_limit.monotonic", return_value=100):
                        self.assertEqual((await client.post("/generate", json=TEXT_REQUEST)).status_code, 200)
                        response = await client.post("/generate", json=TEXT_REQUEST)
                        self.assertEqual(response.status_code, 429)
                        self.assertEqual(response.headers["Retry-After"], wait)
                    with patch("app.rate_limit.monotonic", return_value=100 + int(wait)):
                        self.assertEqual((await client.post("/generate", json=TEXT_REQUEST)).status_code, 200)
                self.assertEqual(len(calls), 2)

    async def test_provider_errors(self):
        cases = [
            (httpx.Response(400, text="secret error"), 503),
            (httpx.Response(401, text="secret error"), 503),
            (httpx.Response(403, text="secret error"), 503),
            (httpx.Response(500, text="secret error"), 503),
            (httpx.Response(429, headers={"Retry-After": "12"}, text="secret error"), 429),
            (httpx.Response(200, content=b"not json"), 502),
            (httpx.Response(200, json={"candidates": []}), 502),
            (httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}), 502),
            (httpx.Response(200, json=candidate("", finish="SAFETY")), 502),
            (httpx.Response(200, json=candidate("partial", finish="MAX_TOKENS")), 502),
            (httpx.Response(200, json=candidate("   ")), 502),
        ]
        for upstream, expected in cases:
            with self.subTest(status=upstream.status_code, expected=expected):
                async with client_for(lambda _: upstream) as client:
                    response = await client.post("/generate", json=TEXT_REQUEST)
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("secret error", response.text)
                if expected == 429:
                    self.assertEqual(response.headers["Retry-After"], "12")

    async def test_rejects_invalid_structured_output(self):
        malformed = {"questions": [{"kind": "fill_in", "text": "2 + 2 = ?", "points": 1}]}
        for text in ("not json", json.dumps(malformed)):
            with self.subTest(text=text):
                async with client_for(lambda _: httpx.Response(200, json=candidate(text))) as client:
                    self.assertEqual((await client.post("/generate", json=JSON_REQUEST)).status_code, 502)

    async def test_wall_clock_timeout_releases_concurrency_slot(self):
        calls = 0

        async def provider(_):
            nonlocal calls
            calls += 1
            if calls == 1:
                await asyncio.sleep(1)
            return httpx.Response(200, json=candidate("Тайлбар"))

        async with client_for(provider, timeout=0.05) as client:
            self.assertEqual((await client.post("/generate", json=TEXT_REQUEST)).status_code, 504)
            self.assertEqual((await client.post("/generate", json=TEXT_REQUEST)).status_code, 200)


class ConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_concurrent_requests_without_using_extra_quota(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def provider(_):
            started.set()
            await release.wait()
            return httpx.Response(200, json=candidate("Тайлбар"))

        settings = Settings(api_key="test", max_concurrent=1, requests_per_minute=2)
        app = create_app(settings, httpx.MockTransport(provider))
        async with app_client(app) as client:
            first = asyncio.create_task(client.post("/generate", json=TEXT_REQUEST))
            try:
                await asyncio.wait_for(started.wait(), timeout=2)
                second = await client.post("/generate", json=TEXT_REQUEST)
                self.assertEqual(second.status_code, 429)
                self.assertEqual(second.headers["Retry-After"], "2")
            finally:
                release.set()
                self.assertEqual((await first).status_code, 200)
            self.assertEqual((await client.post("/generate", json=TEXT_REQUEST)).status_code, 200)
