"""In-memory, thread-safe request throttling for the API."""

from __future__ import annotations

import hashlib
import ipaddress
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
    RATE_LIMIT_ANALYSIS_REQUESTS,
    RATE_LIMIT_ANALYSIS_WINDOW_SECONDS,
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


def _parse_trusted_proxies(raw: frozenset[str]) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Accept both a bare IP and a CIDR range (e.g. the whole Compose subnet).

    A single container's IP on the default bridge network isn't guaranteed
    stable across rebuilds, so trusting one exact address is fragile —
    this lets TRUSTED_PROXY_IPS name the subnet instead (see
    docker-compose.yml's `networks.default.ipam`).
    """
    networks = []
    for entry in raw:
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            continue
    return tuple(networks)


@dataclass(frozen=True)
class RateLimitSettings:
    default: RateLimitRule
    authentication: RateLimitRule
    audio_upload: RateLimitRule
    analysis: RateLimitRule
    public: RateLimitRule
    max_buckets: int
    trusted_proxy_networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]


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
    analysis=RateLimitRule(
        name="analysis",
        requests=RATE_LIMIT_ANALYSIS_REQUESTS,
        window_seconds=RATE_LIMIT_ANALYSIS_WINDOW_SECONDS,
    ),
    public=RateLimitRule(
        name="public",
        requests=RATE_LIMIT_PUBLIC_REQUESTS,
        window_seconds=RATE_LIMIT_PUBLIC_WINDOW_SECONDS,
    ),
    max_buckets=RATE_LIMIT_MAX_BUCKETS,
    trusted_proxy_networks=_parse_trusted_proxies(TRUSTED_PROXY_IPS),
)


class SlidingWindowRateLimiter:
    """Keeps only recent request timestamps and is safe across application threads.

    State is partitioned by rule name: each rule gets its own buckets dict,
    last-seen dict, and lock. Before this, all rules shared one dict under
    one lock, so a single request of any kind paid the cost of scanning
    every identity seen recently across the whole app (every rule, not just
    its own) to discard expired entries — and a burst of traffic on one
    rule (say, "default") could make "analysis" checks slower too, despite
    having nothing to do with each other.
    """

    def __init__(self, max_buckets: int, max_window_seconds: int) -> None:
        self.max_buckets = max_buckets
        self.max_window_seconds = max_window_seconds
        self._buckets: dict[str, dict[str, deque[float]]] = {}
        self._last_seen: dict[str, dict[str, float]] = {}
        self._locks: dict[str, Lock] = {}
        # Guards creating a new rule's partition only — the lookup below is
        # otherwise just a dict read, so this is never on the hot path for
        # a rule that's already been seen once.
        self._structural_lock = Lock()

    def _partition(self, rule_name: str) -> tuple[dict[str, deque[float]], dict[str, float], Lock]:
        lock = self._locks.get(rule_name)
        if lock is None:
            with self._structural_lock:
                lock = self._locks.setdefault(rule_name, Lock())
                self._buckets.setdefault(rule_name, {})
                self._last_seen.setdefault(rule_name, {})
        return self._buckets[rule_name], self._last_seen[rule_name], lock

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
        buckets, last_seen, lock = self._partition(rule.name)

        with lock:
            self._discard_expired(buckets, last_seen, timestamp)
            denied_retry_after = 0
            rule_buckets: list[deque[float]] = []
            cutoff = timestamp - rule.window_seconds

            for key in unique_keys:
                bucket = buckets.setdefault(key, deque())
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                last_seen[key] = timestamp
                rule_buckets.append(bucket)

                if len(bucket) >= rule.requests:
                    retry_after = math.ceil(rule.window_seconds - (timestamp - bucket[0]))
                    denied_retry_after = max(denied_retry_after, max(1, retry_after))

            if denied_retry_after:
                self._trim_to_capacity(buckets, last_seen)
                return False, 0, denied_retry_after

            for bucket in rule_buckets:
                bucket.append(timestamp)
            self._trim_to_capacity(buckets, last_seen)
            remaining = min(rule.requests - len(bucket) for bucket in rule_buckets)
            return True, remaining, 0

    def _discard_expired(
        self,
        buckets: dict[str, deque[float]],
        last_seen: dict[str, float],
        now: float,
    ) -> None:
        stale_before = now - self.max_window_seconds
        stale_keys = [key for key, seen in last_seen.items() if seen <= stale_before]
        for key in stale_keys:
            buckets.pop(key, None)
            last_seen.pop(key, None)

    def _trim_to_capacity(
        self,
        buckets: dict[str, deque[float]],
        last_seen: dict[str, float],
    ) -> None:
        overflow = len(buckets) - self.max_buckets
        if overflow <= 0:
            return

        oldest_keys = sorted(last_seen, key=last_seen.get)[:overflow]
        for key in oldest_keys:
            buckets.pop(key, None)
            last_seen.pop(key, None)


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
                settings.analysis.window_seconds,
                settings.public.window_seconds,
            ),
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        rule = self._select_rule(scope["path"], scope["method"])

        # Solo el login necesita ver el cuerpo (para la llave por usuario,
        # ver _identity_keys) — todo lo demás pasa `receive` tal cual sin
        # tocarlo, para no pagar el costo de bufferear el cuerpo completo
        # en cada subida de audio.
        body = b""
        if rule is self.settings.authentication:
            body, receive = await self._buffer_body(receive)

        keys = self._identity_keys(scope, headers, rule, body)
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

    @staticmethod
    async def _buffer_body(receive: Receive) -> tuple[bytes, Receive]:
        """Consume the request body once, then hand back a receive() that replays it.

        ASGI only lets the body be read once from the original channel — a
        middleware that wants to peek at it (here, the login username) has
        to buffer it and give the app underneath a fresh callable that
        replays the same bytes, or the real handler would see an empty body.
        """
        chunks = []
        more_body = True
        while more_body:
            message = await receive()
            chunks.append(message.get("body", b""))
            more_body = message.get("more_body", False)
        body = b"".join(chunks)

        async def replay_receive() -> Message:
            return {"type": "http.request", "body": body, "more_body": False}

        return body, replay_receive

    def _select_rule(self, path: str, method: str) -> RateLimitRule:
        if path == "/api/auth/login":
            return self.settings.authentication
        if method == "POST" and path.startswith("/api/calls/") and (
            path.endswith("/audio") or path.endswith("/transcription/retry")
        ):
            # Mismo costo real que subir audio (dispara una transcripción
            # completa de Whisper) — comparte su regla, más estricta que
            # la de "default".
            return self.settings.audio_upload
        if method == "POST" and path.startswith("/api/calls/") and path.endswith("/analysis"):
            return self.settings.analysis
        if path in {"/", "/health", "/db-check"} or path.startswith(("/docs", "/openapi.json", "/redoc")):
            return self.settings.public
        return self.settings.default

    def _identity_keys(
        self,
        scope: Scope,
        headers: Headers,
        rule: RateLimitRule,
        body: bytes = b"",
    ) -> tuple[str, ...]:
        authorization = headers.get("authorization", "")
        token_key = None
        if authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
            if token:
                token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
                token_key = f"{rule.name}:token:{token_digest}"

        username_key = None
        if rule is self.settings.authentication and body:
            try:
                payload = json.loads(body)
                username = str(payload.get("username", "")).strip().lower()
            except (json.JSONDecodeError, AttributeError, TypeError):
                username = ""
            if username:
                username_key = f"{rule.name}:user:{username}"

        if token_key:
            # Un token de sesión ya identifica a una sola persona, así que
            # el límite es por usuario, no por IP — varios setters en la
            # misma oficina comparten la misma IP pública, y sumarla aquí
            # los bloquearía entre ellos aunque cada quien tenga su propio
            # límite individual perfectamente sano. (Antes de esto, el
            # límite de 120/min se compartía entre toda la empresa.)
            keys = [token_key]
            if username_key:
                keys.append(username_key)
            return tuple(keys)

        client_ip = self._client_ip(scope, headers)
        keys = [f"{rule.name}:ip:{client_ip}"]
        if username_key:
            keys.append(username_key)
        return tuple(keys)

    def _client_ip(self, scope: Scope, headers: Headers) -> str:
        client = scope.get("client")
        direct_ip_raw = client[0] if client else "unknown"
        direct_ip = self._parse_ip(direct_ip_raw)
        if direct_ip is None or not self._is_trusted_proxy(direct_ip):
            return direct_ip_raw

        # El cliente controla el valor que él mismo manda en este
        # encabezado; solo es confiable la parte que un proxy de confianza
        # agregó. Se lee de derecha a izquierda (el salto más cercano a
        # nosotros) y se para en la primera IP que no sea, a su vez, un
        # proxy de confianza conocido — así alguien no puede simplemente
        # anteponer una IP falsa al encabezado para conseguir una cubeta
        # nueva en cada petición.
        forwarded_for = headers.get("x-forwarded-for", "")
        hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
        for hop in reversed(hops):
            hop_ip = self._parse_ip(hop)
            if hop_ip is not None and not self._is_trusted_proxy(hop_ip):
                return hop
        return direct_ip_raw

    @staticmethod
    def _parse_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
        try:
            return ipaddress.ip_address(value)
        except ValueError:
            return None

    def _is_trusted_proxy(
        self, ip: ipaddress.IPv4Address | ipaddress.IPv6Address
    ) -> bool:
        return any(ip in network for network in self.settings.trusted_proxy_networks)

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
