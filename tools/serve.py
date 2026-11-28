"""Serve the prototype and its local dependencies on loopback."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
import re
from shutil import copyfileobj
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/wasm", ".wasm")
# SHA-256 of the static import map in studio/index.html.
IMPORT_MAP = "'sha256-3J5ThQnhDolx6EqjqAMncTo9GpfA0Jp90il9IXQ4Cxk='"
PUBLIC_PATHS = tuple(map(re.compile, (
    r"studio/(?:[\w-]+\.(?:html|mjs|css)|three/[\w-]+\.glb|local/vision/face_landmarker\.task)",
    r"assets/avatar/(?:manifest\.json|layers/[\w-]+\.png)",
    r"node_modules/@mediapipe/tasks-vision/(?:vision_bundle\.mjs|wasm/[\w.-]+\.(?:js|wasm))",
    r"node_modules/pixi\.js/dist/(?:pixi\.min|packages/unsafe-eval\.min)\.js",
    r"node_modules/three/build/(?:three|three\.core|three\.module)\.js",
    r"node_modules/three/examples/jsm/(?:loaders/GLTFLoader|utils/(?:BufferGeometryUtils|SkeletonUtils))\.js",
)))


class LocalStudio(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_asset(include_body=True)

    def do_HEAD(self):
        self.send_asset(include_body=False)

    def send_asset(self, include_body):
        url = unquote(urlsplit(self.path).path)
        name = "studio/index.html" if url in {"/", "/studio", "/studio/"} else url.removeprefix("/")
        vision_prefix = "studio/local/vision/"
        if name.startswith(vision_prefix) and name != vision_prefix + "face_landmarker.task":
            name = "node_modules/@mediapipe/tasks-vision/" + name.removeprefix(vision_prefix)
        asset = (ROOT / name).resolve()
        if not any(pattern.fullmatch(name) for pattern in PUBLIC_PATHS) or not asset.is_relative_to(ROOT):
            self.send_error(404)
            return
        if not asset.is_file():
            self.send_error(404)
            return
        try:
            stream = asset.open("rb")
        except OSError:
            self.send_error(404)
            return
        with stream:
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(asset)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(asset.stat().st_size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(self), microphone=(self)")
            self.send_header("Content-Security-Policy",
                             f"default-src 'none'; script-src 'self' 'wasm-unsafe-eval' {IMPORT_MAP}; "
                             "style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; "
                             "connect-src 'self'; media-src 'self' blob:; worker-src 'self' blob:; "
                             "base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            if include_body:
                copyfileobj(stream, self.wfile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=3000)
    options = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", options.port), LocalStudio) as server:
        print(f"http://127.0.0.1:{server.server_port}/studio/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
