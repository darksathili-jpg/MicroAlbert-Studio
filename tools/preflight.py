"""Record observed capabilities. Run from any directory with Python 3.10+."""
import argparse
import concurrent.futures
import glob
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {
    "git": ["--version"], "gh": ["--version"], "node": ["--version"],
    "npm": ["--version"], "python": ["--version"], "blender": ["--version"],
    "ffmpeg": ["-version"], "ffprobe": ["-version"], "chromium": ["--version"],
    "inkscape": ["--version"], "gimp": ["--version"], "krita": ["--version"],
    "obs": ["--version"], "espeak": ["--version"], "espeak-ng": ["--version"],
}
SOURCES = {
    "live2d_sdk": "https://docs.live2d.com/en/cubism-sdk-manual/top/",
    "live2d_license": "https://www.live2d.com/en/cubism-sdk/license/",
    "pixijs": "https://pixijs.com/",
    "blender": "https://docs.blender.org/manual/en/latest/",
    "three": "https://threejs.org/docs/",
    "mediapipe": "https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker",
    "obs": "https://obsproject.com/",
}


def run(args, timeout=15):
    try:
        result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return {"exit": result.returncode, "stdout": result.stdout.strip(), "stderr": result.stderr.strip()}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"exit": None, "stdout": "", "stderr": str(error)}


def check_source(entry):
    key, url = entry
    result = run(["curl", "-sSL", "--max-time", "18", "-o", "/dev/null", "-w",
                  "%{http_code} %{url_effective}", url], timeout=22)
    return key, {"url": url, **result}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--network", action="store_true", help="Check documentation URL reachability")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    versions = {}
    for name, options in TOOLS.items():
        path = shutil.which(name)
        versions[name] = {"path": path, "probe": run([path, *options]) if path else None}
    lock = json.loads((ROOT / "reference-lock.json").read_text())
    reference_hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in lock}
    result = {
        "platform": platform.platform(),
        "cpu": run(["lscpu"]),
        "memory": run(["free", "-h"]),
        "device_nodes": {pattern: sorted(glob.glob(pattern)) for pattern in ("/dev/video*", "/dev/snd/*", "/dev/dri/*")},
        "tools": versions,
        "references": {"sha256": reference_hashes, "match": reference_hashes == lock},
        "kit": run(["python", "tools/check.py"]),
        "kit_tests": run(["python", "-m", "unittest", "discover", "-s", "tools", "-p", "test_check.py", "-v"]),
        "documentation": {},
    }
    if args.network:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            result["documentation"] = dict(pool.map(check_source, SOURCES.items()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["references"]["match"] and result["kit"]["exit"] == 0 and result["kit_tests"]["exit"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
