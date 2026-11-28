"""Check the local HTTP boundary with the standard library."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

import serve


class LocalServerTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        (root / "studio").mkdir()
        (root / "studio/index.html").write_text("<p>Avatar</p>", encoding="utf-8")
        (root / "private.txt").write_text("private", encoding="utf-8")
        (root / "node_modules/@mediapipe/tasks-vision").mkdir(parents=True)
        (root / "node_modules/@mediapipe/tasks-vision/vision_bundle.mjs").write_text("export {}")
        settings = patch.object(serve, "ROOT", root)
        settings.start()
        self.addCleanup(settings.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), serve.LocalStudio)
        thread = Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        self.addCleanup(self.connection.close)

    def request(self, path, method="GET"):
        self.connection.request(method, path)
        response = self.connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()

    def test_public_aliases_and_headers(self):
        status, headers, body = self.request("/")
        self.assertEqual((status, body), (200, b"<p>Avatar</p>"))
        self.assertIn("connect-src 'self'", headers["Content-Security-Policy"])
        self.assertEqual(self.request("/studio/", method="HEAD")[2], b"")
        status, headers, body = self.request("/studio/local/vision/vision_bundle.mjs")
        self.assertEqual((status, body), (200, b"export {}"))
        self.assertEqual(headers["Content-Type"], "text/javascript")

    def test_private_artifacts_and_traversal_are_unserved(self):
        for path in ["/evidence/P3/pilot.mp4", "/private.txt", "/studio/%2e%2e/private.txt"]:
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 404)


if __name__ == "__main__":
    unittest.main()
