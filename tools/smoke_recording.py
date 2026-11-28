"""Verify WebM capture through Studio using Chromium's synthetic devices."""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from smoke_browser import QuietStudio


def verify_download(path):
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_entries",
        "stream=codec_name,codec_type,width,height,avg_frame_rate,sample_rate",
        "-of", "json", str(path),
    ]))
    streams = {stream["codec_type"]: stream for stream in probe["streams"]}
    assert streams["video"]["width"] == 1920 and streams["video"]["height"] == 1080
    assert streams["audio"]["codec_name"] == "opus"
    return probe["streams"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    parser.add_argument("--report", type=Path)
    options = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), QuietStudio) as server, sync_playwright() as pw:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            browser = pw.chromium.launch(executable_path=options.chromium, args=[
                "--use-fake-device-for-media-stream", "--use-gl=angle",
                "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
            ])
            origin = f"http://127.0.0.1:{server.server_port}"
            with browser.new_context(accept_downloads=True) as context:
                context.grant_permissions(["camera", "microphone"], origin=origin)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/studio/")
                status = page.locator("#status")
                expect(status).to_have_text(re.compile("Rig prêt"), timeout=45000)
                record = page.locator("#record")
                expect(record).to_be_disabled()
                page.locator("#camera").click()
                expect(status).to_have_text(re.compile("Webcam locale"), timeout=45000)
                expect(record).to_be_enabled()
                record.click()
                record_status = page.locator("#record-status")
                expect(record_status).to_have_text("Enregistrement local en cours…")
                page.wait_for_timeout(2200)
                record.click()
                link = page.locator("#record-download")
                expect(link).to_be_visible(timeout=15000)
                with page.expect_download() as downloaded:
                    link.click()
                with TemporaryDirectory() as temporary:
                    local_video = Path(temporary) / "synthetic.webm"
                    downloaded.value.save_as(local_video)
                    streams = verify_download(local_video)
                page.evaluate("""() => {
                  document.querySelector('#input').srcObject.getVideoTracks()[0]
                    .dispatchEvent(new Event('ended'));
                }""")
                expect(status).to_have_text("Webcam déconnectée")
                expect(record).to_be_disabled()
                assert page.locator("#input").evaluate("video => video.srcObject === null")
                page.evaluate("""() => {
                  navigator.mediaDevices.getUserMedia = async () => {
                    throw new DOMException('Refus injecté par le test', 'NotAllowedError');
                  };
                }""")
                page.locator("#camera").click()
                expect(status).to_have_text(re.compile("Webcam indisponible · NotAllowedError"))
                assert not errors, errors
            result = {"status": "PASS", "testInput": "Périphériques synthétiques de Chromium",
                      "chromium": browser.version, "streams": streams,
                      "runtimeErrors": errors, "fileRetained": False,
                      "injectedEventChecks": ["video track ended", "camera permission denied"]}
            browser.close()
        finally:
            server.shutdown()
            worker.join()
    report = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if options.report:
        options.report.write_text(report, encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
