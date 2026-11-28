"""Export paired replay excerpts from the two live candidate renderers."""
import argparse
import base64
from pathlib import Path
from shutil import which
import subprocess

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
FPS = 12
EXCERPTS = (
    (6900, 8350, "Clignements gauche et droite"),
    (25700, 26700, "Sourire et regard"),
    (35400, 37500, "Ouverture et arrondi"),
    (41100, 43200, "Yaw +20° et −20°"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--chromium", default="chromium")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/P2/comparaison.mp4")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    address = f"http://127.0.0.1:{args.port}"
    flags = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
    encode = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
              "-c:v", "mjpeg", "-i", "pipe:0", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "21",
              "-movflags", "+faststart", str(args.output)]
    output = subprocess.Popen(encode, stdin=subprocess.PIPE)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=which(args.chromium) or args.chromium, headless=True, args=flags)
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(address + "/") else route.abort())
            page.goto(address + "/studio/?capture=1&witness=1")
            page.evaluate("""async () => {
              const {createRenderer} = await import('/studio/renderer.mjs');
              const {replayAt} = await import('/studio/replay.mjs');
              const comparison = document.createElement('canvas');
              comparison.width = 1280;
              comparison.height = 640;
              const context = comparison.getContext('2d', {alpha: false});
              const engines = [];
              for (const name of ['pixi', 'three']) {
                const portrait = document.createElement('canvas');
                portrait.width = 640;
                portrait.height = 540;
                engines.push({portrait, renderer: await createRenderer(portrait, {engine: name})});
              }
              window.captureComparison = ({ms, label}) => {
                context.fillStyle = '#f0e5d8';
                context.fillRect(0, 0, 1280, 640);
                const frame = replayAt(ms);
                engines.forEach(({portrait, renderer}, index) => {
                  renderer.draw(frame);
                  context.drawImage(portrait, index * 640, 47);
                });
                context.fillStyle = '#3b302e';
                context.fillRect(639, 47, 2, 540);
                context.font = 'bold 24px sans-serif';
                context.fillText('PixiJS · grille déformable', 34, 34);
                context.fillText('Blender/glTF · Three.js', 674, 34);
                context.font = '20px sans-serif';
                context.fillText(label + ' · replay synthétique commun', 34, 618);
                return comparison.toDataURL('image/jpeg', .87).split(',')[1];
              };
            }""")
            for start, end, label in EXCERPTS:
                total = round((end - start) * FPS / 1000)
                for index in range(total):
                    frame = page.evaluate("window.captureComparison", {"ms": start + index * 1000 / FPS, "label": label})
                    output.stdin.write(base64.b64decode(frame))
            browser.close()
    finally:
        output.stdin.close()
        status = output.wait()
    if status:
        raise RuntimeError(f"FFmpeg s’est terminé avec le code {status}")


if __name__ == "__main__":
    main()
