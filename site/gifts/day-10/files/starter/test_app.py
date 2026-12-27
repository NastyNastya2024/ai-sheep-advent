#!/usr/bin/env python3
"""Интеграционные тесты: python3 -m unittest -v test_app.py."""

import http.cookiejar
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from app import Config, Server


class FakeAI(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(body)
        if self.server.fail:
            self.send_response(503)
            self.end_headers()
            return
        payload = json.dumps({"choices": [{"message": {"content": "Тестовое описание от AI."}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class Client:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(self, path, method="GET", data=None, headers=None):
        headers = dict(headers or {})
        body = None
        if data is not None:
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers)
        try:
            response = self.opener.open(req, timeout=10)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
            content_type = response.headers.get("Content-Type", "")
            return response.status if hasattr(response, "status") else response.code, (
                json.loads(raw) if "application/json" in content_type else raw.decode()
            )


class AppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ai = ThreadingHTTPServer(("127.0.0.1", 0), FakeAI)
        self.ai.fail = False
        self.ai.requests = []
        self.ai_thread = threading.Thread(target=self.ai.serve_forever, daemon=True)
        self.ai_thread.start()
        self.env = patch.dict(os.environ, {
            "DATABASE_PATH": str(Path(self.temp.name) / "test.db"),
            "AI_MODE": "demo",
            "MONTHLY_LIMIT": "2",
            "PAYMENT_URL": "",
        })
        self.env.start()
        self.log = patch("app.Handler.log_message", lambda *args: None)
        self.log.start()
        self.start_server()

    def start_server(self):
        self.server = Server(("127.0.0.1", 0), Config())
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.client = Client(self.base)

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def tearDown(self):
        self.stop_server()
        self.ai.shutdown()
        self.ai.server_close()
        self.ai_thread.join()
        self.log.stop()
        self.env.stop()
        self.temp.cleanup()

    def register(self, client=None, email="owner@example.com"):
        client = client or self.client
        return client.request("/api/register", "POST", {"email": email, "password": "test-password-123"})

    def generate(self, client=None, **overrides):
        data = {"product": "Кружка", "details": "Белая керамика, объём 300 мл", "tone": "friendly"}
        data.update(overrides)
        return (client or self.client).request("/api/generate", "POST", data)

    def test_full_flow_and_persistence(self):
        self.assertEqual(self.client.request("/")[0], 200)
        self.assertEqual(self.client.request("/app.js")[0], 200)
        self.assertEqual(self.generate()[0], 401)
        self.assertEqual(self.register()[0], 200)
        status, data = self.generate()
        self.assertEqual(status, 201)
        self.assertIn("Кружка", data["item"]["result"])

        self.stop_server()
        self.start_server()
        self.assertEqual(self.client.request("/api/login", "POST", {
            "email": "owner@example.com", "password": "wrong-password"
        })[0], 401)
        self.assertEqual(self.client.request("/api/login", "POST", {
            "email": "owner@example.com", "password": "test-password-123"
        })[0], 200)
        state = self.client.request("/api/state")[1]
        self.assertEqual(len(state["items"]), 1)
        self.assertEqual(state["used"], 1)

        item_id = state["items"][0]["id"]
        self.assertEqual(self.client.request(f"/api/items/{item_id}", "DELETE")[0], 200)
        state = self.client.request("/api/state")[1]
        self.assertEqual(state["items"], [])
        self.assertEqual(state["used"], 1)
        self.client.request("/api/logout", "POST", {})
        self.assertIsNone(self.client.request("/api/state")[1]["user"])

    def test_isolation_validation_and_limits(self):
        self.register()
        item_id = self.generate()[1]["item"]["id"]
        other = Client(self.base)
        self.register(other, "other@example.com")
        self.assertEqual(other.request("/api/state")[1]["items"], [])
        self.assertEqual(other.request(f"/api/items/{item_id}", "DELETE")[0], 404)
        self.assertEqual(self.generate(details="мало")[0], 400)
        self.assertEqual(self.generate(tone=[])[0], 400)
        self.assertEqual(self.generate()[0], 201)
        self.assertEqual(self.generate()[0], 429)
        self.assertEqual(self.client.request(
            "/api/logout", "POST", {}, headers={"Origin": "https://other.example"}
        )[0], 403)

    def test_waitlist(self):
        self.assertEqual(self.client.request("/api/waitlist", "POST", {
            "email": "lead@example.com", "consent": False
        })[0], 400)
        for _ in range(2):
            self.assertEqual(self.client.request("/api/waitlist", "POST", {
                "email": "lead@example.com", "consent": True
            })[0], 200)
        with self.server.store.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM waitlist").fetchone()[0], 1)

    def test_live_api_and_failure(self):
        self.register()
        with patch.dict(os.environ, {
            "AI_MODE": "live",
            "LLM_BASE_URL": f"http://127.0.0.1:{self.ai.server_port}/v1",
            "LLM_MODEL": "test-model",
        }):
            self.server.config = Config()
        status, data = self.generate()
        self.assertEqual(status, 201)
        self.assertEqual(data["item"]["result"], "Тестовое описание от AI.")
        self.assertEqual(len(self.ai.requests), 1)

        self.ai.fail = True
        with patch("sys.stderr"):
            self.assertEqual(self.generate()[0], 502)
        state = self.client.request("/api/state")[1]
        self.assertEqual(state["used"], 1)
        self.assertEqual(len(state["items"]), 1)


if __name__ == "__main__":
    unittest.main()
