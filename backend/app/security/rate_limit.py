"""In-memory, thread-safe request throttling for the API."""

from __future__ import annotations

import hashlib
import json
import math
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import (
    RATE_LIMIT_AUDIO_REQUESTS,
    RATE_LIMIT_AUDIO_WINDOW_SECONDS,
    RATE_LIMIT_AUTH_REQUESTS,
    RATE_LIMIT_AUTH_WINDOW_SECONDS,
    RATE_LIMIT_DEFAULT_REQUESTS,
    RATE_LIMIT_DEFAULT_WINDOW_SECONDS,
    RATE_LIMIT_MAX_BUCKETS,
    RATE_LIMIT_PUBLIC_REQUESTS,
    RATE_LIMIT_PUBLIC_WINDOW_SECONDS,
    TRUSTED_PROXY_IPS,
)


@dataclass(frozen=True)
class RateLimitRule:
    name: str
    requests: int
    window_seconds: int


@dataclass(frozen=True)
class RateLimitSettings:
    default: RateLimitRule
    authentication: RateLimitRule
    audio_upload: RateLimitRule
    public: RateLimitRule
    max_buckets: int
    trusted_proxy_ips: frozenset[str]


DEFAULT_RATE_LIMIT_SETTINGS = RateLimitSettings(
    default=RateLimitRule(
        name="default",
        requests=RATE_LIMIT_DEFAULT_REQUESTS,
        window_seconds=RATE_LIMIT_DEFAULT_WINDOW_SECONDS,
    ),
    authentication=RateLimitRule(
        name="authentication",
        requests=RATE_LIMIT_AUTH_REQUESTS,
        window_seconds=RATE_LIMIT_AUTH_WINDOW_SECONDS,
    ),
    audio_upload=RateLimitRule(
        name="audio_upload",
        requests=RATE_LIMIT_AUDIO_REQUESTS,
        window_seconds=RATE_LIMIT_AUDIO_WINDOW_SECONDS,
    ),
    public=RateLimitRule(
        name="public",
        requests=RATE_LIMIT_PUBLIC_REQUESTS,
        window_seconds=RATE_LIMIT_PUBLIC_WINDOW_SECONDS,
    ),
    max_buckets=RATE_LIMIT_MAX_BUCKETS,
    trusted_proxy_ips=TRUSTED_PROXY_IPS,
)


class SlidingWindowRateLimiter:
    """Keeps only recent request timestamps and is safe across application threads."""

    def __init__(self, max_buckets: int, max_window_seconds: int) -> None:
        self.max_buckets = max_buckets
        self.max_window_seconds = max_window_seconds
        self._buckets: dict[str, deque[float]] = {}
        self._last_seen: dict[str, float] = {}
        self._lock = Lock()

    def check_and_record(
        self,
        keys: Iterable[str],
        rule: RateLimitRule,
        *,
        now: float | None = None,
    ) -> tuple[bool, int, int]:
        """Atomically check all identity keys, then record only an allowed request."""
        timestamp = monotonic() if now is None else now
        unique_keys = tuple(dict.fromkeys(keys))

        with self._lock:
            self._discard_expired(timestamp)
            denied_retry_after = 0
            buckets: list[deque[float]] = []
            cutoff = timestamp - rule.window_seconds

            for key in unique_keys:
                bucket = self._buckets.setdefault(key, deque())
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                self._last_seen[key] = timestamp
                buckets.append(bucket)

                if len(bucket) >= rule.requests:
                    retry_after = math.ceil(rule.window_seconds - (timestamp - bucket[0]))
                    denied_retry_after = max(denied_retry_after, max(1, retry_after))

            if denied_retry_after:
                self._trim_to_capacity()
                return False, 0, denied_retry_after

            for bucket in buckets:
                bucket.append(timestamp)
            self._trim_to_capacity()
            remaining = min(rule.requests - len(bucket) for bucket in buckets)
            return True, remaining, 0

    def _discard_expired(self, now: float) -> None:
        stale_before = now - self.max_window_seconds
        stale_keys = [
            key for key, last_seen in self._last_seen.items() if last_seen <= stale_before
        ]
        for key in stale_keys:
            self._buckets.pop(key, None)
            self._last_seen.pop(key, None)

    def _trim_to_capacity(self) -> None:
        overflow = len(self._buckets) - self.max_buckets
        if overflow <= 0:
            return

        oldest_keys = sorted(self._last_seen, key=self._last_seen.get)[:overflow]
        for key in oldest_keys:
            self._buckets.pop(key, None)
            self._last_seen.pop(key, None)


class RateLimitMiddleware:
    """Applies a per-source and per-token rate limit before every HTTP endpoint."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        settings: RateLimitSettings = DEFAULT_RATE_LIMIT_SETTINGS,
        limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self.app = app
        self.settings = settings
        self.limiter = limiter or SlidingWindowRateLimiter(
            max_buckets=settings.max_buckets,
            max_window_seconds=max(
                settings.default.window_seconds,
                settings.authentication.window_seconds,
                settings.audio_upload.window_seconds,
                settings.public.window_seconds,
            ),
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        rule = self._select_rule(scope["path"], scope["method"])
        keys = self._identity_keys(scope, headers, rule)
        allowed, remaining, retry_after = self.limiter.check_and_record(keys, rule)

        if not allowed:
            await self._send_rate_limit_response(send, rule, retry_after)
            return

        async def send_with_rate_limit_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers_list = list(message.get("headers", []))
                headers_list.extend(
                    (
                        (b"x-ratelimit-limit", str(rule.requests).encode("ascii")),
                        (b"x-ratelimit-remaining", str(remaining).encode("ascii")),
                    )
                )
                message = {**message, "headers": headers_list}
            await send(message)

        await self.app(scope, receive, send_with_rate_limit_headers)

    def _select_rule(self, path: str, method: str) -> RateLimitRule:
        if path == "/api/auth/login":
            return self.settings.authentication
        if method == "POST" and path.startswith("/api/calls/") and path.endswith("/audio"):
            return self.settings.audio_upload
        if path in {"/", "/health", "/db-check"} or path.startswith(("/docs", "/openapi.json", "/redoc")):
            return self.settings.public
        return self.settings.default

    def _identity_keys(self, scope: Scope, headers: Headers, rule: RateLimitRule) -> tuple[str, ...]:
        client_ip = self._client_ip(scope, headers)
        keys = [f"{rule.name}:ip:{client_ip}"]

        authorization = headers.get("authorization", "")
        if authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
            if token:
                token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
                keys.append(f"{rule.name}:token:{token_digest}")
        return tuple(keys)

    def _client_ip(self, scope: Scope, headers: Headers) -> str:
        client = scope.get("client")
        direct_ip = client[0] if client else "unknown"
        if direct_ip not in self.settings.trusted_proxy_ips:
            return direct_ip

        forwarded_for = headers.get("x-forwarded-for", "")
        forwarded_ip = forwarded_for.split(",", 1)[0].strip()
        return forwarded_ip or direct_ip

    @staticmethod
    async def _send_rate_limit_response(
        send: Send,
        rule: RateLimitRule,
        retry_after: int,
    ) -> None:
        body = json.dumps(
            {
                "detail": "Demasiadas solicitudes. Intenta nuevamente más tarde.",
            }
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 429,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"retry-after", str(retry_after).encode("ascii")),
                    (b"x-ratelimit-limit", str(rule.requests).encode("ascii")),
                    (b"x-ratelimit-remaining", b"0"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
