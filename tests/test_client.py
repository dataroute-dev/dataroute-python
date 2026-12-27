"""Unit tests for dataroute-python using a local HTTP mock server."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
import unittest
import urllib.parse

SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from dataroute import Artifact, DataRouteClient, DataRouteError  # noqa: E402


class _MockState:
    def __init__(self) -> None:
        self.last_request = {}


class TestDataRouteClient(unittest.TestCase):
    server: ThreadingHTTPServer
    thread: threading.Thread
    base_url: str
    state: _MockState

    @classmethod
    def setUpClass(cls) -> None:
        state = _MockState()
        cls.state = state

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def _handle(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length) if length > 0 else b""
                json_body = json.loads(raw_body.decode("utf-8")) if raw_body else None

                state.last_request = {
                    "method": self.command,
                    "path": parsed.path,
                    "query": dict(urllib.parse.parse_qsl(parsed.query)),
                    "auth": self.headers.get("Authorization"),
                    "idempotency_key": self.headers.get("Idempotency-Key"),
                    "freshness_mode": self.headers.get("X-Freshness-Mode"),
                    "max_age": self.headers.get("X-Freshness-Max-Age-Sec"),
                    "stale_if_error": self.headers.get("X-Freshness-Stale-If-Error-Sec"),
                    "body": json_body,
                }

                if parsed.path == "/v1/catalog":
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "service": "dataroute",
                            "api_version": "v1",
                            "currency": "USD",
                            "billing_rule": "http_200_schema_valid_only",
                            "routes": [{"id": "search-suggest", "price_micro_usd": 500}],
                        },
                    )
                    return

                if parsed.path == "/v1/account":
                    if self.headers.get("Authorization") != "Bearer dr_test_key":
                        self._send_json(
                            401,
                            {
                                "ok": False,
                                "request_id": "req_auth_fail",
                                "error": {
                                    "code": "invalid_api_key",
                                    "message": "Invalid API key",
                                    "retryable": False,
                                },
                                "billing": {
                                    "billable": False,
                                    "http_status": 401,
                                    "charge_micro_usd": 0,
                                    "charge_usd": "0.000000",
                                    "currency": "USD",
                                },
                            },
                        )
                        return
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "account": {"id": "acc_1", "balance_micro_usd": 100000},
                            "key": {"id": "key_1", "prefix": "dr_live_"},
                            "billing": {"billable": False, "charge_micro_usd": 0},
                        },
                    )
                    return

                if parsed.path == "/v1/requests/req_01ABC":
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "receipt": {"requestId": "req_01ABC", "chargeMicroUsd": 500},
                            "billing": {"billable": False, "charge_micro_usd": 0},
                        },
                    )
                    return

                if parsed.path.startswith("/v1/web/artifacts/"):
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    payload = b"\x89PNG\r\n\x1a\n"
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return

                if parsed.path == "/v1/search/suggest" and state.last_request["query"].get("q") == "trigger_429":
                    self._send_json(
                        429,
                        {
                            "ok": False,
                            "request_id": "req_rate_429",
                            "route": "GET /v1/search/suggest",
                            "error": {
                                "code": "rate_limited",
                                "message": "Too many requests",
                                "retryable": True,
                            },
                            "billing": {
                                "billable": False,
                                "http_status": 429,
                                "schema_valid": False,
                                "currency": "USD",
                                "charge_micro_usd": 0,
                                "charge_usd": "0.000000",
                            },
                        },
                    )
                    return

                self._send_json(
                    200,
                    {
                        "ok": True,
                        "request_id": "req_mock_200",
                        "route": f"{self.command} {parsed.path}",
                        "data": {"echo_path": parsed.path},
                        "provenance": {
                            "domain": "social",
                            "failover_attempts": 0,
                            "latency_ms": 25,
                            "fetched_at": "2026-04-01T00:00:00Z",
                            "served_at": "2026-04-01T00:00:00Z",
                        },
                        "billing": {
                            "billable": True,
                            "http_status": 200,
                            "schema_valid": True,
                            "currency": "USD",
                            "charge_micro_usd": 1250,
                            "charge_usd": "0.001250",
                            "balance_after_micro_usd": 98750,
                            "balance_after_usd": "0.098750",
                        },
                    },
                )

            def _send_json(self, status: int, obj: dict) -> None:
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self) -> None:
                self._handle()

            def do_POST(self) -> None:
                self._handle()

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_all_20_live_routes_and_headers(self) -> None:
        client = DataRouteClient("dr_test_key", base_url=self.base_url)
        opts = {
            "idempotency_key": "idem-py-001",
            "freshness_mode": "refresh",
            "freshness_max_age_sec": 120,
            "freshness_stale_if_error_sec": 300,
        }

        cases = [
            ("GET", "/v1/social/x/tweets/1894012345678901234", {}, None, lambda: client.x_tweet("1894012345678901234", **opts)),
            ("GET", "/v1/social/x/users/OpenAI", {}, None, lambda: client.x_user("OpenAI", **opts)),
            ("GET", "/v1/social/x/users/OpenAI/timeline", {"limit": "20", "include_replies": "true", "cursor": "c1"}, None, lambda: client.x_timeline("OpenAI", limit=20, include_replies=True, cursor="c1", **opts)),
            ("GET", "/v1/social/x/users/OpenAI/following", {"limit": "10", "cursor": "c2"}, None, lambda: client.x_following("OpenAI", limit=10, cursor="c2", **opts)),
            ("GET", "/v1/social/x/search", {"q": "dataroute", "sort": "top", "limit": "20"}, None, lambda: client.x_search("dataroute", sort="top", limit=20, **opts)),
            ("GET", "/v1/social/reddit/posts", {"subreddit": "LocalLLaMA", "sort": "hot", "time": "day", "limit": "10"}, None, lambda: client.reddit_posts(subreddit="LocalLLaMA", sort="hot", time="day", limit=10, **opts)),
            ("GET", "/v1/social/reddit/threads/1h8z9x2", {"sort": "top", "depth": "3", "limit": "15"}, None, lambda: client.reddit_thread("1h8z9x2", sort="top", depth=3, limit=15, **opts)),
            ("GET", "/v1/social/youtube/videos/dQw4w9WgXcQ", {"lang": "en", "include_transcript": "true"}, None, lambda: client.youtube_video("dQw4w9WgXcQ", lang="en", include_transcript=True, **opts)),
            ("GET", "/v1/social/youtube/channels/OpenAI", {"tab": "videos", "sort": "latest", "limit": "10"}, None, lambda: client.youtube_channel("OpenAI", tab="videos", sort="latest", limit=10, **opts)),
            ("GET", "/v1/social/tiktok/profiles/tiktok", {}, None, lambda: client.tiktok_profile("tiktok", **opts)),
            ("GET", "/v1/social/tiktok/videos/7345678901234567890", {}, None, lambda: client.tiktok_video("7345678901234567890", **opts)),
            ("GET", "/v1/social/instagram/profiles/instagram", {}, None, lambda: client.instagram_profile("instagram", **opts)),
            ("GET", "/v1/sites/dataroute.dev/profile", {}, None, lambda: client.site_profile("dataroute.dev", **opts)),
            ("GET", "/v1/sites/vercel.com/ranks", {}, None, lambda: client.site_ranks("vercel.com", **opts)),
            ("POST", "/v1/web/markdown", {}, {"url": "https://dataroute.dev", "mode": "auto", "freshness": "reuse"}, lambda: client.web_markdown("https://dataroute.dev", mode="auto", freshness="reuse", **opts)),
            ("POST", "/v1/web/screenshot", {}, {"url": "https://dataroute.dev", "viewport": "desktop", "full_page": True, "freshness": "refresh"}, lambda: client.web_screenshot("https://dataroute.dev", viewport="desktop", full_page=True, freshness="refresh", **opts)),
            ("POST", "/v1/web/dossier", {}, {"url": "https://dataroute.dev", "depth": "basic", "freshness": "reuse"}, lambda: client.web_dossier("https://dataroute.dev", depth="basic", freshness="reuse", **opts)),
            ("POST", "/v1/web/extract", {}, {"url": "https://dataroute.dev", "prompt": "Extract pricing", "schema": {"name": "string"}, "mode": "auto", "max_chars": 8000}, lambda: client.web_extract("https://dataroute.dev", "Extract pricing", schema={"name": "string"}, mode="auto", max_chars=8000, **opts)),
            ("GET", "/v1/search/suggest", {"q": "dataroute", "gl": "us", "hl": "en"}, None, lambda: client.search_suggest("dataroute", gl="us", hl="en", **opts)),
            ("GET", "/v1/search/serp", {"q": "dataroute api", "gl": "us", "hl": "en", "num": "5"}, None, lambda: client.search_serp("dataroute api", gl="us", hl="en", num=5, **opts)),
        ]

        self.assertEqual(len(cases), 20)
        for method, path, query, body, fn in cases:
            with self.subTest(path=path):
                res = fn()
                self.assertTrue(res["ok"])
                self.assertEqual(res["request_id"], "req_mock_200")
                req = self.state.last_request
                self.assertEqual(req["method"], method)
                self.assertEqual(req["path"], path)
                self.assertEqual(req["query"], query)
                self.assertEqual(req["body"], body)
                self.assertEqual(req["auth"], "Bearer dr_test_key")
                self.assertEqual(req["idempotency_key"], "idem-py-001")
                self.assertEqual(req["freshness_mode"], "refresh")
                self.assertEqual(req["max_age"], "120")
                self.assertEqual(req["stale_if_error"], "300")

    def test_utility_endpoints_and_artifact(self) -> None:
        anon = DataRouteClient("", base_url=self.base_url)
        cat = anon.catalog()
        self.assertTrue(cat["ok"])
        self.assertEqual(cat["service"], "dataroute")

        with DataRouteClient("dr_test_key", base_url=self.base_url) as client:
            acc = client.account()
            self.assertEqual(acc["account"]["balance_micro_usd"], 100000)

            receipt = client.request_receipt("req_01ABC")
            self.assertEqual(receipt["receipt"]["requestId"], "req_01ABC")

            sha = "a" * 64
            artifact = client.web_artifact(sha)
            self.assertIsInstance(artifact, Artifact)
            self.assertEqual(artifact.sha256, sha)
            self.assertEqual(artifact.content_type, "image/png")
            self.assertTrue(artifact.data.startswith(b"\x89PNG"))

    def test_error_handling_and_env_key(self) -> None:
        prev = os.environ.get("DATAROUTE_API_KEY")
        os.environ["DATAROUTE_API_KEY"] = "dr_test_key"
        try:
            client = DataRouteClient(base_url=self.base_url)
            with self.assertRaises(DataRouteError) as ctx:
                client.search_suggest("trigger_429")
            err = ctx.exception
            self.assertEqual(err.status_code, 429)
            self.assertEqual(err.request_id, "req_rate_429")
            self.assertEqual(err.code, "rate_limited")
            self.assertTrue(err.retryable)
            self.assertIn("req_rate_429", str(err))
        finally:
            if prev is None:
                os.environ.pop("DATAROUTE_API_KEY", None)
            else:
                os.environ["DATAROUTE_API_KEY"] = prev


if __name__ == "__main__":
    unittest.main()
