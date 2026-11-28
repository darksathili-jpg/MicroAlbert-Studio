"""Compare PixiJS and Three.js on one portrait and one deterministic replay."""
import argparse
import base64
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
from shutil import which
import statistics
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
TIMESTAMPS = {"neutral": 0, "blink-left": 7180, "blink-right": 8180,
              "smile": 26500, "jaw": 36000, "round": 37000,
              "yaw-positive": 41500, "yaw-negative": 43000, "roll": 47500}


def p95(samples):
    return sorted(samples)[math.ceil(.95 * len(samples)) - 1]


def summarize(series):
    intervals = series["intervalsMs"]
    render = series["drawSubmitMs"]
    return {
        "frameCount": len(intervals),
        "meanFps": round(1000 / statistics.mean(intervals), 3),
        "p95IntervalMs": p95(intervals),
        "pctIntervalsOver100Ms": round(100 * sum(x > 100 for x in intervals) / len(intervals), 3),
        "p95DrawSubmitMs": round(p95(render), 3),
    }


def inference(page, image, count):
    return page.evaluate("""async ({source, count}) => {
      const { createLocalFaceLandmarker, mediapipeExpression } = await import('/studio/tracking.mjs');
      const picture = new Image();
      picture.src = source;
      await picture.decode();
      const input = document.createElement('canvas');
      input.width = 640;
      input.height = 480;
      const ctx = input.getContext('2d');
      const scale = Math.min(input.width / picture.width, input.height / picture.height);
      const w = picture.width * scale, h = picture.height * scale;
      ctx.drawImage(picture, (input.width - w) / 2, (input.height - h) / 2, w, h);
      const missing = document.createElement('canvas');
      missing.width = input.width; missing.height = input.height;
      const model = await createLocalFaceLandmarker();
      try {
        let result, timestamp = performance.now();
        const samples = [], expressions = [];
        for (let index = 0; index < count + 10; index++) {
          const begin = performance.now();
          result = model.detectForVideo(input, timestamp);
          if (index >= 10) {
            samples.push(performance.now() - begin);
            expressions.push(mediapipeExpression(result));
          }
          timestamp += 34;
        }
        let absent;
        for (let index = 0; index < 8; index++) {
          absent = model.detectForVideo(missing, timestamp);
          timestamp += 34;
        }
        return {
          count: result.faceLandmarks[0]?.length ?? 0,
          categories: result.faceBlendshapes[0]?.categories.length ?? 0,
          matrix: result.facialTransformationMatrixes[0]?.data ?? [],
          frame: mediapipeExpression(result),
          blankFaceCount: absent.faceLandmarks.length,
          inferenceMs: samples, expressions,
        };
      } finally { model.close(); }
    }""", {"source": "data:image/jpeg;base64," + base64.b64encode(image.read_bytes()).decode(), "count": count})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--chromium", default="chromium")
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "P2")
    parser.add_argument("--engines", nargs="+", choices=["pixi", "three"], default=["pixi", "three"])
    parser.add_argument("--warm-ms", type=int, default=10_000)
    parser.add_argument("--sample-ms", type=int, default=60_000)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--witness", action="store_true")
    parser.add_argument("--inference-image", type=Path)
    parser.add_argument("--inference-only", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.warm_ms < 0 or args.sample_ms < 250 or args.repeats < 1:
        parser.error("Durées ou répétitions invalides")
    if args.inference_only and not args.inference_image:
        parser.error("--inference-only exige --inference-image")
    address = f"http://127.0.0.1:{args.port}"
    options = {"warmMs": args.warm_ms, "sampleMs": args.sample_ms}
    executable = which(args.chromium) or args.chromium
    chromium = subprocess.check_output([args.chromium, "--version"], text=True).strip()
    args_env = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    report = {
        "platform": platform.platform(), "chromium": chromium, "chromiumArgs": args_env,
        "viewport": {"width": 1920, "height": 1080}, "procedure": vars(args).copy(),
        "command": [sys.executable, *sys.argv], "engines": {},
    }
    report["procedure"] = {k: str(v) if isinstance(v, Path) else v for k, v in report["procedure"].items()}
    server = None
    try:
        try:
            with urlopen(address + "/studio/", timeout=2):
                pass
        except URLError:
            logfile = (args.out / "server.log").open("w")
            try:
                server = subprocess.Popen([sys.executable, str(ROOT / "tools/serve.py"), "--port", str(args.port)],
                                          stdout=logfile, stderr=logfile)
                for _ in range(30):
                    try:
                        with urlopen(address + "/studio/", timeout=.5):
                            break
                    except URLError:
                        time.sleep(.1)
                else:
                    raise RuntimeError("Le serveur local ne répond pas")
            finally:
                logfile.close()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=executable, headless=True, args=args_env)
            targets = [args.engines[0]] if args.inference_only else args.engines
            for index, engine in enumerate(targets):
                page = browser.new_page(viewport=report["viewport"], device_scale_factor=1)
                errors, external = [], []
                page.on("pageerror", lambda error: errors.append(str(error)))
                def route_request(route):
                    url = route.request.url
                    if url.startswith(address + "/") or url.startswith(("data:", "blob:")):
                        route.continue_()
                    else:
                        external.append(url)
                        route.abort()
                page.route("**/*", route_request)
                witness = args.witness or args.inference_only
                page.goto(f"{address}/studio/?capture=1&engine={engine}&witness={int(witness)}")
                deadline = time.monotonic() + 30
                while not page.evaluate("Boolean(window.microAlbert || window.microAlbertError)"):
                    if time.monotonic() >= deadline:
                        raise RuntimeError(f"{engine}: démarrage interrompu: {errors=}")
                    time.sleep(.1)
                failure = page.evaluate("window.microAlbertError")
                if failure:
                    raise RuntimeError(f"{engine}: {failure}")
                if index == 0 and args.inference_image:
                    result = inference(page, args.inference_image, 30)
                    result["imageSha256"] = hashlib.sha256(args.inference_image.read_bytes()).hexdigest()
                    result["p95InferenceMs"] = p95(result["inferenceMs"])
                    if all(result["expressions"]):
                        result["staticImageStdDev"] = {
                            key: statistics.stdev(frame[key] for frame in result["expressions"])
                            for key in ("yaw", "pitch", "roll", "jawOpen")
                        }
                    result["external"] = external
                    result["errors"] = errors
                    if result["count"] != 478 or result["categories"] != 52 or result["frame"] is None or result["blankFaceCount"] != 0 or external or errors:
                        raise RuntimeError(f"Validation d'inférence échouée: {result}")
                    (args.out / "mediapipe-inference.json").write_text(json.dumps(result, indent=2) + "\n")
                    print(f"MediaPipe: {result['count']} points, {result['categories']} expressions, p95 {result['p95InferenceMs']:.2f} ms", flush=True)
                if args.inference_only:
                    break
                engine_report = page.evaluate("window.microAlbert.info")
                engine_report.update({"repetitions": [], "externalRequests": external, "errors": errors})
                report["engines"][engine] = engine_report
                for label, ms in TIMESTAMPS.items():
                    encoded = page.evaluate("""ms => {
                      microAlbert.renderAt(ms);
                      return microAlbert.canvas.toDataURL().split(',')[1];
                    }""", ms)
                    (args.out / f"{engine}-{label}.png").write_bytes(base64.b64decode(encoded))
                with (args.out / f"{engine}-raw.csv").open("w", newline="") as output:
                    writer = csv.writer(output)
                    writer.writerow(["run", "frame", "interval_ms", "draw_submit_ms"])
                    for repetition in range(1, args.repeats + 1):
                        result = page.evaluate("options => microAlbert.measure(options)", options)
                        for frame, (interval, submit) in enumerate(zip(result["intervalsMs"], result["drawSubmitMs"])):
                            writer.writerow([repetition, frame, interval, submit])
                        output.flush()
                        summary = summarize(result)
                        engine_report["repetitions"].append(summary)
                        print(f"{engine} {repetition}/{args.repeats}: {summary}", flush=True)
                if external or errors:
                    raise RuntimeError(f"{engine}: {errors=} {external=}")
                page.close()
            browser.close()
    finally:
        if server:
            server.terminate()
            server.wait(timeout=5)
    if len(targets) == 2 and not args.inference_only:
        report["pixelDifferences"] = {}
        for name in TIMESTAMPS:
            a = Image.open(args.out / f"pixi-{name}.png").convert("RGBA")
            b = Image.open(args.out / f"three-{name}.png").convert("RGBA")
            difference = ImageChops.difference(a, b)
            report["pixelDifferences"][name] = {
                "meanAbsoluteChannelError": ImageStat.Stat(difference).mean,
                "alphaBoundsPixi": a.getchannel("A").getbbox(),
                "alphaBoundsThree": b.getchannel("A").getbbox(),
            }
    if not args.inference_only:
        (args.out / "renderer-benchmark.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
