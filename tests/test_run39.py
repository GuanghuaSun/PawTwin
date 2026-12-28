"""Verify local HTTP behavior using a fresh ephemeral port and disposable state."""
from http.client import HTTPConnection
import json
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from src import rooms39, serve55


class HTTPTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(rooms39.routing(test_only=True))
        self.state = {"dinov2": "ready", "hsv": "ready"}
        self.server = self.enterContext(serve55.Server("127.0.0.1", 0, 0,
                                        rooms39.Rooms(folder), self.state.__getitem__))
        self.host = "127.0.0.1:" + str(self.server.server_port)
        thread = Thread(target=self.server.serve_forever, args=(.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def call(self, path, status=200, key="", get=False, **headers):
        conn = HTTPConnection(self.host, timeout=4)
        try:
            conn.request("GET" if get else "POST", path, None if get else b"{}",
                         {"X-Room": key, "Content-Type": "application/json",
                          "Origin": "http://" + self.host, **headers})
            response = conn.getresponse()
            data = response.read()
            self.assertEqual(response.status, status)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertIn("frame-ancestors 'none'", response.getheader("Content-Security-Policy"))
            return json.loads(data) if "json" in response.getheader("Content-Type") else data
        finally:
            conn.close()

    def test_check_authority_and_origin(self):
        self.call("/room", 403, Origin="http://localhost")
        self.call("/room", 403, Host="example.invalid")
        grant = self.call("/room")
        self.call("/desk", 403)
        self.call("/desk", 403, grant["owner"])
        self.call("/approve", 403, grant["desk"])
        self.call("/save", 403, grant["audit"])
        self.assertEqual(self.call("/desk", 200, grant["desk"])["n"], 0)
        self.call("/close", 200, grant["manage"])
        self.call("/alive", 403, grant["owner"])

    def test_model_and_database_health(self):
        self.assertEqual(self.call("/readyz", get=True)["state"], "ready")
        self.state["dinov2"] = "model_error"
        self.assertEqual(self.call("/healthz", get=True)["state"], "degraded")
        self.call("/readyz", 503, get=True)
        self.state["hsv"] = "gallery_error"
        self.call("/healthz", 503, get=True)
        self.state.update(hsv="ready", dinov2="ready")
        with patch.object(self.server.probe, "writable", return_value=False):
            self.call("/healthz", 503, get=True)
            self.call("/livez", 200, get=True)

    def test_resources(self):
        self.call("/", get=True)
        for route in ("/owner", "/desk", "/audit"):
            self.assertIn(b'/role.js', self.call(route, get=True))
        self.assertNotIn(b"location.hash.slice", self.call("/desk.js", get=True))
        self.call("/state", 404, get=True)
        self.call("/private", 404, get=True)

    def test_request_limits(self):
        grant = self.call("/room")
        self.call("/desk", 413, grant["desk"], **{"Content-Length": "10000"})
        self.call("/action", 403, grant["audit"], **{"Content-Length": "11000"})
