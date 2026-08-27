import asyncio
import sys
import unittest
from pathlib import Path

from starlette.types import ASGIApp, Receive, Scope, Send

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.security.rate_limit import (
    RateLimitMiddleware,
    RateLimitRule,
    RateLimitSettings,
    SlidingWindowRateLimiter,
)


def make_test_settings() -> RateLimitSettings:
    return RateLimitSettings(
        default=RateLimitRule("default", requests=2, window_seconds=60),
        authentication=RateLimitRule("authentication", requests=1, window_seconds=60),
        audio_upload=RateLimitRule("audio_upload", requests=1, window_seconds=600),
        public=RateLimitRule("public", requests=2, window_seconds=60),
        max_buckets=100,
        trusted_proxy_ips=frozenset(),
    )


async def successful_endpoint(scope: Scope, receive: Receive, send: Send) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b'{}'})


async def request(app: ASGIApp, path: str, method: str = "GET", headers: dict[str, str] | None = None):
    messages: list[dict] = []
    body_sent = False

    async def receive() -> dict:
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": [
            (name.lower().encode("ascii"), value.encode("ascii"))
            for name, value in (headers or {}).items()
        ],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }
    await app(scope, receive, send)
    return next(message for message in messages if message["type"] == "http.response.start")


class RateLimitTests(unittest.TestCase):
    def test_sliding_window_rejects_then_allows_after_window(self) -> None:
        limiter = SlidingWindowRateLimiter(max_buckets=10, max_window_seconds=10)
        rule = RateLimitRule("test", requests=2, window_seconds=10)

        self.assertTrue(limiter.check_and_record(("test:ip:127.0.0.1",), rule, now=0)[0])
        self.assertTrue(limiter.check_and_record(("test:ip:127.0.0.1",), rule, now=1)[0])
        allowed, remaining, retry_after = limiter.check_and_record(
            ("test:ip:127.0.0.1",), rule, now=5
        )
        self.assertFalse(allowed)
        self.assertEqual(remaining, 0)
        self.assertEqual(retry_after, 5)
        self.assertTrue(limiter.check_and_record(("test:ip:127.0.0.1",), rule, now=10)[0])

    def test_middleware_limits_every_path_and_returns_standard_headers(self) -> None:
        app = RateLimitMiddleware(successful_endpoint, settings=make_test_settings())

        first = asyncio.run(request(app, "/resource", headers={"X-Forwarded-For": "203.0.113.10"}))
        second = asyncio.run(request(app, "/resource", headers={"X-Forwarded-For": "198.51.100.20"}))
        blocked = asyncio.run(request(app, "/resource"))

        first_headers = dict(first["headers"])
        blocked_headers = dict(blocked["headers"])
        self.assertEqual(first["status"], 200)
        self.assertEqual(second["status"], 200)
        self.assertEqual(first_headers[b"x-ratelimit-limit"], b"2")
        self.assertEqual(blocked["status"], 429)
        self.assertEqual(blocked_headers[b"x-ratelimit-remaining"], b"0")
        self.assertGreaterEqual(int(blocked_headers[b"retry-after"]), 1)

    def test_authentication_and_audio_routes_use_stricter_rules(self) -> None:
        app = RateLimitMiddleware(successful_endpoint, settings=make_test_settings())

        self.assertEqual(asyncio.run(request(app, "/api/auth/login", "POST"))["status"], 200)
        self.assertEqual(asyncio.run(request(app, "/api/auth/login", "POST"))["status"], 429)
        self.assertEqual(asyncio.run(request(app, "/api/calls/10/audio", "POST"))["status"], 200)
        self.assertEqual(asyncio.run(request(app, "/api/calls/10/audio", "POST"))["status"], 429)
