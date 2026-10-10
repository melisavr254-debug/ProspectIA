import asyncio
import ipaddress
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
        analysis=RateLimitRule("analysis", requests=1, window_seconds=600),
        public=RateLimitRule("public", requests=2, window_seconds=60),
        max_buckets=100,
        trusted_proxy_networks=(),
    )


async def successful_endpoint(scope: Scope, receive: Receive, send: Send) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b'{}'})


async def request(
    app: ASGIApp,
    path: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes = b"",
    client_ip: str = "127.0.0.1",
):
    messages: list[dict] = []
    body_sent = False

    async def receive() -> dict:
        nonlocal body_sent
        if not body_sent:
            body_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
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
        "client": (client_ip, 50000),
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

    def test_analysis_route_has_its_own_rule(self) -> None:
        app = RateLimitMiddleware(successful_endpoint, settings=make_test_settings())

        self.assertEqual(asyncio.run(request(app, "/api/calls/10/analysis", "POST"))["status"], 200)
        self.assertEqual(asyncio.run(request(app, "/api/calls/10/analysis", "POST"))["status"], 429)
        # No comparte cubeta con audio_upload aunque ambos cuelguen de
        # /api/calls/10/... — cada ruta tiene su propia regla.
        self.assertEqual(asyncio.run(request(app, "/api/calls/10/audio", "POST"))["status"], 200)

    def test_two_tokens_sharing_one_ip_do_not_block_each_other(self) -> None:
        # Este es el bug real: dos setters en la misma oficina (misma IP
        # pública) no deben compartir una sola cubeta solo por estar
        # detrás del mismo proxy. Con token, cada quien tiene la suya.
        app = RateLimitMiddleware(successful_endpoint, settings=make_test_settings())
        same_ip = "10.0.0.5"

        first_user = asyncio.run(
            request(
                app, "/resource",
                headers={"Authorization": "Bearer token-ana"},
                client_ip=same_ip,
            )
        )
        second_user = asyncio.run(
            request(
                app, "/resource",
                headers={"Authorization": "Bearer token-beto"},
                client_ip=same_ip,
            )
        )
        third_for_first_user = asyncio.run(
            request(
                app, "/resource",
                headers={"Authorization": "Bearer token-ana"},
                client_ip=same_ip,
            )
        )
        # default permite 2 por ventana — ana ya usó sus 2 (first + third),
        # beto apenas va en 1, así que nada de esto debería tronar entre
        # ellos por compartir IP.
        self.assertEqual(first_user["status"], 200)
        self.assertEqual(second_user["status"], 200)
        self.assertEqual(third_for_first_user["status"], 200)

    def test_login_is_also_keyed_by_username_in_the_request_body(self) -> None:
        app = RateLimitMiddleware(successful_endpoint, settings=make_test_settings())
        body = b'{"username": "ana", "password": "x"}'

        allowed = asyncio.run(
            request(app, "/api/auth/login", "POST", body=body, client_ip="203.0.113.1")
        )
        # Misma IP, mismo usuario, regla de 1/min -> la segunda se bloquea
        # aunque llegara desde una IP distinta (prueba que la llave por
        # usuario también se aplica, no solo la de IP).
        blocked_different_ip = asyncio.run(
            request(app, "/api/auth/login", "POST", body=body, client_ip="198.51.100.9")
        )
        self.assertEqual(allowed["status"], 200)
        self.assertEqual(blocked_different_ip["status"], 429)

    def test_untrusted_proxy_header_is_ignored(self) -> None:
        # Sin TRUSTED_PROXY_IPS configurado (el default en esta prueba),
        # un X-Forwarded-For que el cliente mande no debe poder suplantar
        # la IP real para conseguir una cubeta nueva en cada petición.
        app = RateLimitMiddleware(successful_endpoint, settings=make_test_settings())

        first = asyncio.run(
            request(app, "/resource", headers={"X-Forwarded-For": "1.1.1.1"}, client_ip="10.0.0.9")
        )
        second = asyncio.run(
            request(app, "/resource", headers={"X-Forwarded-For": "2.2.2.2"}, client_ip="10.0.0.9")
        )
        blocked = asyncio.run(
            request(app, "/resource", headers={"X-Forwarded-For": "3.3.3.3"}, client_ip="10.0.0.9")
        )
        self.assertEqual(first["status"], 200)
        self.assertEqual(second["status"], 200)
        self.assertEqual(blocked["status"], 429)

    def test_trusted_proxy_subnet_uses_rightmost_untrusted_hop(self) -> None:
        settings = RateLimitSettings(
            default=RateLimitRule("default", requests=1, window_seconds=60),
            authentication=RateLimitRule("authentication", requests=10, window_seconds=60),
            audio_upload=RateLimitRule("audio_upload", requests=10, window_seconds=600),
            analysis=RateLimitRule("analysis", requests=10, window_seconds=600),
            public=RateLimitRule("public", requests=10, window_seconds=60),
            max_buckets=100,
            trusted_proxy_networks=(ipaddress.ip_network("172.28.0.0/24"),),
        )
        app = RateLimitMiddleware(successful_endpoint, settings=settings)

        # El proxy (172.28.0.2, de confianza) agrega la IP real al final;
        # un cliente que intente anteponer una IP falsa para cambiar de
        # cubeta no lo logra, porque se lee de derecha a izquierda.
        real_client = asyncio.run(
            request(
                app, "/resource",
                headers={"X-Forwarded-For": "9.9.9.9, 203.0.113.50"},
                client_ip="172.28.0.2",
            )
        )
        same_client_again = asyncio.run(
            request(
                app, "/resource",
                headers={"X-Forwarded-For": "8.8.8.8, 203.0.113.50"},
                client_ip="172.28.0.2",
            )
        )
        self.assertEqual(real_client["status"], 200)
        self.assertEqual(same_client_again["status"], 429)
