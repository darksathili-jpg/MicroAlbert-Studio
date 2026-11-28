"""Record the actual articulated browser renderer as a 60-second pilot."""

import argparse
import base64
import io
import json
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

from pilot_sync import VIDEO_HALO, image_feature, pack_features
from serve import LocalStudio

WIDTH, HEIGHT, FPS, SECONDS = 1920, 1080, 30, 60
ROOT = Path(__file__).resolve().parents[1]


class QuietStudio(LocalStudio):
    def log_message(self, *_args):
        pass


BROWSER_SETUP = """
async ({speech, width, height}) => {
  const { replayAt } = await import('/studio/replay.mjs');
  const { canvas: transparent, draw, info, witness } = window.microAlbert;
  if (transparent.width !== width || transparent.height !== height) {
    throw new Error('Le canevas de Studio ne correspond pas à la résolution contractuelle.');
  }
  const output = document.createElement('canvas');
  output.width = width;
  output.height = height;
  const ctx = output.getContext('2d', { alpha: false });
  const matte = ctx.createRadialGradient(width * .5, height * .52, 20,
                                       width * .5, height * .52, width * .53);
  matte.addColorStop(0, '#29455f');
  matte.addColorStop(1, '#101d2d');
  const phrases = speech.utterances.map(line => ({
    ...line, cues: speech.mouthCues.filter(cue => cue.ms >= line.startMs && cue.ms <= line.endMs)
  }));
  function text(value, x, y, size, color = '#e8eef4', weight = 400, align = 'left') {
    ctx.fillStyle = color;
    ctx.font = `${weight} ${size}px "DejaVu Sans", sans-serif`;
    ctx.textAlign = align;
    ctx.fillText(value, x, y);
  }
  const lines = [
    'Bonjour, je suis microAlbert.',
    'Aujourd’hui, nous allons découvrir comment un modèle de langage',
    'transforme une phrase en une succession de tokens.'
  ];
  let previousRasterKey, previousImage;
  window.capturePilot = (ms, animateMouth = true) => {
    const phraseIndex = phrases.findIndex(line => ms >= line.startMs && ms <= line.endMs);
    const frame = replayAt(ms, animateMouth ? phrases[phraseIndex]?.cues ?? [] : []);
    const { timestamp, ...scene } = frame;
    const rasterKey = JSON.stringify([scene, phraseIndex]);
    if (rasterKey === previousRasterKey) return previousImage;
    draw(frame);
    ctx.fillStyle = matte;
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(transparent, 0, 0);
    text('microAlbert Studio', 64, 88, 38, '#edf3f8', 650);
    text(witness ? 'TÉMOIN TECHNIQUE · AVATAR PROVISOIRE' : 'PILOTE · PORTRAIT CANDIDAT',
         66, 127, 22, '#b9cbdc', 550);
    text('REPLAY · VOIX SYNTHÉTIQUE', width - 64, 86, 22, '#d9e4ed', 550, 'right');
    text(frame.segment, width - 64, 124, 24, '#b9cbdc', 400, 'right');
    if (!frame.tracked) {
      text('Perte de suivi du scénario', width - 64, 162, 21, '#ffbc94', 550, 'right');
    }
    if (phraseIndex >= 0) {
      const caption = phraseIndex === 0 ? lines : [phrases[phraseIndex].text];
      const boxHeight = caption.length * 38 + 30;
      ctx.fillStyle = 'rgba(8, 17, 28, .91)';
      ctx.fillRect(width * .22, height - boxHeight - 33, width * .56, boxHeight);
      for (const [index, line] of caption.entries()) {
        text(line, width * .5, height - boxHeight + 3 + index * 38, 27, '#fff', 400, 'center');
      }
    }
    previousRasterKey = rasterKey;
    previousImage = output.toDataURL('image/jpeg', .93).split(',')[1];
    return previousImage;
  };
  const dimensions = info.portraitDimensions;
  const scale = Math.min(width / dimensions.width, height / dimensions.height);
  const pivot = witness ? [.5, 392 / 640] : (
    await (await fetch('/assets/avatar/manifest.json')).json()
  ).layers.find(layer => layer.id === 'mouth').pivot;
  const x = (width - dimensions.width * scale) / 2 + pivot[0] * dimensions.width * scale;
  const y = (height - dimensions.height * scale) / 2 + pivot[1] * dimensions.height * scale;
  return {
    ...info,
    roi: [Math.round(x - 88), Math.round(y - 46), 176, 92],
  };
}
"""


def candidate_events(metadata):
    strongest = []
    vowels = {"voyelles ouvertes", "voyelles ouvertes arrondies",
              "voyelles fermées arrondies", "voyelles fermées étirées"}
    for utterance in metadata["utterances"]:
        phones = utterance["phonemes"]
        selected = []
        for index, phone in enumerate(phones[1:-1], start=1):
            last_group, next_group = phones[index - 1]["viseme"], phones[index + 1]["viseme"]
            if phone["viseme"] not in vowels or phone["viseme"] in (last_group, next_group):
                continue
            if phone["endSample"] - phone["relativeSample"] < metadata["sampleRate"] * .045:
                continue
            if selected and phone["centerMs"] - selected[-1]["centerMs"] < 680:
                continue
            selected.append(phone)
        strongest.extend(selected)
    if len(strongest) < 3:
        raise ValueError("Trop peu d’événements phonétiques distincts pour le pilote.")
    return [{
        "ipa": phone["ipa"],
        "phonemeCenterMs": phone["centerMs"],
        "frame": round(phone["centerMs"] * FPS / 1000),
        "renderMs": round(round(phone["centerMs"] * FPS / 1000) * 1000 / FPS, 3),
    } for phone in strongest]


def encode_frames(args, page, anchors, renderer):
    needed_frames = {
        frame
        for anchor in anchors
        for frame in range(anchor["frame"] - VIDEO_HALO, anchor["frame"] + VIDEO_HALO + 1)
    }
    features = {}
    check_centers = {anchor["frame"] for anchor in anchors}
    inactive = {}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(".working.mp4")
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "warning", "-y",
        "-f", "image2pipe", "-framerate", str(FPS), "-vcodec", "mjpeg", "-i", "pipe:0",
        "-i", str(args.evidence / "speech.flac"), "-map", "0:v:0", "-map", "1:a:0",
        "-filter_threads", "2", "-c:v", "libx264", "-threads", "4", "-preset", "veryfast",
        "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-t", str(SECONDS), "-movflags", "+faststart", str(temporary),
    ]
    try:
        with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
            try:
                for index in range(FPS * SECONDS):
                    media = base64.b64decode(page.evaluate("ms => window.capturePilot(ms)", index * 1000 / FPS))
                    if index in needed_frames:
                        with Image.open(io.BytesIO(media)) as image:
                            features[index] = image_feature(image, renderer["roi"])
                    if index in check_centers:
                        control = base64.b64decode(page.evaluate(
                            "ms => window.capturePilot(ms, false)", index * 1000 / FPS,
                        ))
                        with Image.open(io.BytesIO(control)) as image:
                            inactive[index] = image_feature(image, renderer["roi"])
                    process.stdin.write(media)
                    if index % (FPS * 10) == 0:
                        print(f"Trame {index}/{FPS * SECONDS}", flush=True)
                process.stdin.close()
            except BaseException:
                process.kill()
                raise
            if process.wait():
                raise subprocess.CalledProcessError(process.returncode, command)
        temporary.replace(args.output)
    finally:
        temporary.unlink(missing_ok=True)
    excluded = []
    for anchor in anchors:
        frame = anchor["frame"]
        changed = float(np.abs(features[frame].astype(np.int16) - inactive[frame]).mean())
        anchor["mouthActivationMeanDiff"] = round(changed, 4)
        if changed < .35:
            excluded.append(anchor)
            continue
        anchor["imageFeatures"] = pack_features([
            features[i] for i in range(frame - VIDEO_HALO, frame + VIDEO_HALO + 1)
        ])
    return [anchor for anchor in anchors if "imageFeatures" in anchor], excluded


def capture(args):
    speech = json.loads((args.evidence / "speech.json").read_text(encoding="utf-8"))
    anchors = candidate_events(speech)
    with ThreadingHTTPServer(("127.0.0.1", 0), QuietStudio) as server, sync_playwright() as playwright:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        denied_requests = []
        try:
            browser = playwright.chromium.launch(
                executable_path=args.chromium, headless=True,
                args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"],
            )
            browser_version = browser.version
            page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})

            def enforce_local(route):
                url = route.request.url
                if url.startswith(origin + "/"):
                    route.continue_()
                else:
                    denied_requests.append(url)
                    route.abort()

            page.route("**/*", enforce_local)
            page.goto(f"{origin}/studio/?capture=1&engine={args.engine}&witness={int(args.witness)}")
            deadline = time.monotonic() + 45
            while not page.evaluate("Boolean(window.microAlbert || window.microAlbertError)"):
                if time.monotonic() >= deadline:
                    raise TimeoutError("Le studio local n’a pas chargé le rig en 45 secondes.")
                time.sleep(.1)
            failure = page.evaluate("window.microAlbertError")
            if failure:
                raise RuntimeError(f"Le studio n’a pas chargé le rig : {failure}")
            renderer = page.evaluate(BROWSER_SETUP, {
                "speech": speech, "width": WIDTH, "height": HEIGHT,
            })
            anchors, excluded = encode_frames(args, page, anchors, renderer)
            browser.close()
            if denied_requests:
                raise RuntimeError(f"Les requêtes externes suivantes ont été bloquées : {denied_requests}")
        finally:
            server.shutdown()
            worker.join()

    result = {
        "source": "témoin provisoire" if args.witness else "portrait candidat A01",
        "video": str(args.output), "renderer": renderer, "browser": browser_version,
        "width": WIDTH, "height": HEIGHT, "fps": FPS, "durationSeconds": SECONDS,
        "roi": renderer["roi"], "deniedExternalRequests": denied_requests,
        "anchors": anchors, "opticallyExcludedAnchors": excluded,
    }
    (args.evidence / "sync-reference.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print(f"{args.output} · {FPS * SECONDS} trames · {len(anchors)} événements de synchronisation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("pixi", "three"), default="pixi")
    parser.add_argument("--chromium", default="/usr/bin/chromium")
    parser.add_argument("--evidence", type=Path, default=Path("evidence/P3"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--witness", action="store_true")
    args = parser.parse_args()
    if args.witness and args.evidence.resolve() == (ROOT / "evidence/P3").resolve():
        parser.error("Un témoin exige un dossier de preuves distinct du pilote.")
    if args.output is None:
        args.output = args.evidence / ("temoin-technique.mp4" if args.witness else "pilote.mp4")
    capture(args)


if __name__ == "__main__":
    main()
