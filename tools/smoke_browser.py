"""Exercise the localhost entry point with installed Chromium and Playwright."""
import argparse
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from serve import LocalStudio


class QuietStudio(LocalStudio):
    def log_message(self, *_):
        pass


def frame_digest(page, timestamp):
    frame = page.evaluate("""ms => {
        window.microAlbert.renderAt(ms);
        return window.microAlbert.canvas.toDataURL();
    }""", timestamp)
    return sha256(frame.encode()).hexdigest()


def smoke(browser, origin, engine, no_camera):
    requests, external, failures = [], [], []
    with browser.new_context(service_workers="block") as context:
        def route_request(route):
            url = route.request.url
            requests.append(url.replace(origin, "localhost"))
            if urlsplit(url).netloc != urlsplit(origin).netloc:
                external.append(url)
                route.abort()
            else:
                route.continue_()
        context.route("**/*", route_request)
        page = context.new_page()
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.on("response", lambda response: failures.append(
            f"HTTP {response.status} {response.url.replace(origin, 'localhost')}"
        ) if response.status >= 400 else None)
        page.add_init_script("""
            window.cspViolations = [];
            document.addEventListener('securitypolicyviolation', event => {
                window.cspViolations.push(event.blockedURI);
            });
        """)
        status = page.locator("#status")
        page.goto(f"{origin}/studio/?engine={engine}")
        expect(status).to_have_text(re.compile("Rig prêt"), timeout=45000)
        info = page.evaluate("() => window.microAlbert.info")
        first, yaw, repeated = [frame_digest(page, ms) for ms in (0, 41500, 0)]
        assert first == repeated and yaw != first, "Le replay doit être déterministe et animé."
        assert info["engine"] == engine and info["layerCount"] >= 19
        camera_status = None
        if no_camera:
            page.locator("#camera").click()
            expect(status).to_have_text(re.compile("Webcam indisponible"), timeout=45000)
            camera_status = status.inner_text()
            assert "NotFoundError" in camera_status, camera_status
            assert any(url.endswith("face_landmarker.task") for url in requests)
            assert any(url.endswith(".wasm") for url in requests)
        csp = page.evaluate("() => window.cspViolations")
        assert not failures and not external and not csp, (failures, external, csp)
    return {"engine": info, "replayFrameHashes": [first, yaw, repeated],
            "cameraStatus": camera_status, "requests": requests,
            "externalRequests": external, "httpOrRuntimeErrors": failures,
            "cspViolations": csp}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", default=os.environ.get("CHROMIUM", "/usr/bin/chromium"))
    parser.add_argument("--check-no-camera", action="store_true", help="Run only on a machine without a webcam")
    parser.add_argument("--report", type=Path)
    options = parser.parse_args()
    args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    with ThreadingHTTPServer(("127.0.0.1", 0), QuietStudio) as server, sync_playwright() as pw:
        request_thread = Thread(target=server.serve_forever)
        request_thread.start()
        try:
            browser = pw.chromium.launch(executable_path=options.chromium, args=args)
            origin = f"http://127.0.0.1:{server.server_port}"
            observation = {"status": "PASS", "browser": browser.version, "results": [
                smoke(browser, engine=engine, origin=origin,
                      no_camera=options.check_no_camera and engine == "pixi")
                for engine in ("pixi", "three")
            ]}
            browser.close()
        finally:
            server.shutdown()
            request_thread.join()
    report = json.dumps(observation, ensure_ascii=False, indent=2) + "\n"
    if options.report:
        options.report.write_text(report, encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
