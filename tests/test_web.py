"""The one web client (sg/common/web.py), against a local server."""
import gzip
import http.server
import json
import threading
import time
import unittest

from sg.common import web

BACKOFF = web._backoff


class Handler(http.server.BaseHTTPRequestHandler):
    hits: dict = {}
    seen: list = []

    def do_GET(self):
        n = Handler.hits[self.path] = Handler.hits.get(self.path, 0) + 1
        Handler.seen.append((time.monotonic(), self.headers.get("User-Agent")))
        if self.path.startswith("/json"):
            self._send(200, json.dumps({"q": self.path.split("q=")[-1]}).encode())
        elif self.path == "/gz":
            self._send(200, gzip.compress(b'{"ok": 1}'), {"Content-Encoding": "gzip"})
        elif self.path == "/missing":
            self._send(404, b"idDoesNotExist")
        elif self.path == "/flaky":
            self._send(503, b"") if n < 3 else self._send(200, b"[1]")
        elif self.path == "/down":
            self._send(500, b"")

    def _send(self, code, body, headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Client(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        web._backoff = lambda attempt, headers: 0.0

    @classmethod
    def tearDownClass(cls):
        web._backoff = BACKOFF
        cls.server.shutdown()
        cls.server.server_close()

    def test_json_params_and_user_agent(self):
        self.assertEqual(web.get_json(self.base + "/json", {"q": "x"}, pace=0), {"q": "x"})
        self.assertTrue(Handler.seen[-1][1].startswith("synthetic-genealogy/"))
        self.assertEqual(web.get_json(self.base + "/gz", pace=0), {"ok": 1})

    def test_client_errors_are_answers(self):
        r = web.get(self.base + "/missing", pace=0)
        self.assertEqual((r.status, r.ok, r.body), (404, False, b"idDoesNotExist"))
        with self.assertRaises(web.Refused) as e:
            web.get_json(self.base + "/missing", pace=0)
        self.assertEqual(e.exception.status, 404)

    def test_retries_then_unreachable(self):
        self.assertEqual(web.get_json(self.base + "/flaky", pace=0), [1])
        self.assertEqual(Handler.hits["/flaky"], 3)
        with self.assertRaises(web.Unreachable):
            web.get(self.base + "/down", tries=2, pace=0)
        self.assertIsInstance(web.Unreachable("x"), RuntimeError)   # callers catch RuntimeError

    def test_pacing_per_host(self):
        Handler.seen.clear()
        for _ in range(3):
            web.get(self.base + "/json?q=p", pace=0.2)
        gaps = [b[0] - a[0] for a, b in zip(Handler.seen, Handler.seen[1:])]
        self.assertTrue(all(g >= 0.19 for g in gaps), gaps)

    def test_backoff(self):
        self.assertEqual(BACKOFF(0, {"Retry-After": "7"}), 7.0)
        self.assertEqual([BACKOFF(a, None) for a in (0, 1, 2, 9)], [5.0, 10.0, 20.0, 300.0])


if __name__ == "__main__":
    unittest.main()
