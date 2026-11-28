"""Export and verify the independent paint groups of the editable avatar."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
AVATAR = ROOT / "assets" / "avatar"
SOURCE = AVATAR / "microalbert.svg"
SVG = "http://www.w3.org/2000/svg"
INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
XLINK = "http://www.w3.org/1999/xlink"
CANVAS = 2048
GRID = 1024
PROVENANCE = "Reconstruction vectorielle manuelle d’après references/A01-validee.png et references/original.webp"
LICENSE = "Ressource de projet dérivée des références contractuelles, sans licence tierce ajoutée"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", INKSCAPE)
ET.register_namespace("xlink", XLINK)

# Anatomical right appears on the left of the screen in the frontal view.
LAYERS = {
    "torso": ((512, 952), None, {"rollDegrees": [-3, 3]}),
    "neck": ((512, 715), "torso", {"yawDegrees": [-20, 20], "rollDegrees": [-15, 15]}),
    "hair-back": ((512, 620), "face", {"lagDegrees": [-3, 3]}),
    "ear-right": ((348, 484), "face", {"translateX": [-9, 9]}),
    "ear-left": ((676, 484), "face", {"translateX": [-9, 9]}),
    "face": (
        (512, 620), "neck", {"yawDegrees": [-20, 20], "pitchDegrees": [-15, 15], "rollDegrees": [-15, 15]},
    ),
    "eye-right": ((429, 443), "face", {"scaleY": [0, 1]}),
    "eye-left": ((595, 443), "face", {"scaleY": [0, 1]}),
    "pupil-right": ((429, 438), "eye-right", {"translateX": [-24, 24], "translateY": [-9, 9]}),
    "pupil-left": ((595, 438), "eye-left", {"translateX": [-24, 24], "translateY": [-9, 9]}),
    "lid-right": ((429, 443), "face", {"blink": [0, 1]}),
    "lid-left": ((595, 443), "face", {"blink": [0, 1]}),
    "brow-right": ((428, 397), "face", {"translateY": [-16, 8], "rollDegrees": [-8, 8]}),
    "brow-left": ((596, 397), "face", {"translateY": [-16, 8], "rollDegrees": [-8, 8]}),
    "mouth": ((512, 576), "face", {"scaleX": [0.47, 1.28], "scaleY": [0.12, 1.35]}),
    "upper-teeth": ((512, 576), "mouth", {"visibility": [0, 1]}),
    "lower-lip": ((512, 576), "mouth", {"translateY": [-3, 8]}),
    "moustache": ((512, 546), "face", {"translateY": [-4, 5], "rollDegrees": [-2, 2]}),
    "hair-front": ((512, 620), "face", {"lagDegrees": [-3, 3]}),
}

EYE_MASKS = {
    "right": "M377 445q22-32 52-26 27 2 42 24-22 9-45 13-32 3-49-11Z",
    "left": "M647 445q-22-32-52-26-27 2-42 24 22 9 45 13 32 3 49-11Z",
}


def render(source, out, config_home):
    process = subprocess.run(
        [
            "inkscape",
            str(source),
            "--export-area-page",
            f"--export-filename={out}",
        ],
        check=False, capture_output=True, text=True,
        env={**os.environ, "XDG_CONFIG_HOME": str(config_home), "XDG_CACHE_HOME": str(config_home)},
    )
    if process.returncode:
        raise RuntimeError(f"Inkscape exited {process.returncode}: {process.stderr}")
    with Image.open(out) as image:
        if image.mode != "RGBA" or image.size != (CANVAS, CANVAS):
            raise ValueError(f"Unexpected mode or dimensions: {out}")
        png_info = PngImagePlugin.PngInfo()
        png_info.add(b"sRGB", b"\x00")
        image.load()
        image.save(out, pnginfo=png_info)


def paint_groups():
    document = ET.parse(SOURCE).getroot()
    for element in document.iter():
        if element.tag.rsplit("}", 1)[-1] in {"image", "foreignObject", "script"}:
            raise ValueError("Avatar source must consist of independently editable vector elements")
        for attribute, value in element.attrib.items():
            if attribute.rsplit("}", 1)[-1] == "href" and not value.startswith("#"):
                raise ValueError("Avatar source must be self-contained")

    groups = {child.get("id"): child for child in document.findall(f"{{{SVG}}}g")}
    if tuple(groups) != tuple(LAYERS):
        raise ValueError("SVG group names or paint order differ from the manifest definitions")
    definitions = document.find(f"{{{SVG}}}defs")
    if definitions is None:
        raise ValueError("SVG source is missing its shared definitions")
    return document, definitions, groups


def export(folder):
    document, definitions, groups = paint_groups()
    rows = []
    (folder / "layers").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="microalbert-svg-") as temporary:
        scratch = Path(temporary)
        for z, (name, (pivot, parent, motion)) in enumerate(LAYERS.items()):
            group = groups[name]
            layer_doc = ET.Element(document.tag, document.attrib)
            layer_doc.append(definitions)
            layer_doc.append(group)
            if name.startswith("lid-") or name == "upper-teeth":
                group.attrib.pop("style", None)
            # These transforms record the rest pose in the editable composite; the
            # renderer receives unposed assets and controls them continuously.
            group.attrib.pop("transform", None)
            layer_svg = scratch / f"{name}.svg"
            ET.ElementTree(layer_doc).write(layer_svg, encoding="utf-8")
            file = f"layers/{name}.png"
            render(layer_svg, folder / file, scratch)
            rows.append(
                {
                    "id": name,
                    "file": file,
                    "z": z,
                    "pivot": [value / GRID for value in pivot],
                    "parent": parent,
                    "motion": motion,
                    "provenance": PROVENANCE,
                    "license": LICENSE,
                    "sha256": hashlib.sha256((folder / file).read_bytes()).hexdigest(),
                }
            )
        render(SOURCE, folder / "neutral.png", scratch)
    manifest = {
        "canvas": {"width": CANVAS, "height": CANVAS, "colorSpace": "sRGB"},
        "source": "microalbert.svg",
        "neutral": "neutral.png",
        "pivotConvention": "normalized [x,y] from upper left; left/right anatomical",
        "translationUnits": "pixels on the 1024 × 1024 source grid",
        "eyeMasks": {"viewBox": [0, 0, GRID, GRID], **EYE_MASKS},
        "layers": rows,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verify(folder):
    expected = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    actual = json.loads((AVATAR / "manifest.json").read_text(encoding="utf-8"))
    for recorded, generated in zip(actual["layers"], expected["layers"], strict=True):
        digest = hashlib.sha256((AVATAR / recorded["file"]).read_bytes()).hexdigest()
        if recorded.pop("sha256") != digest:
            raise ValueError(f"Published checksum mismatch: {recorded['id']}")
        generated.pop("sha256")
    if expected != actual:
        raise ValueError("Published metadata differs from the source manifest")
    files = ["neutral.png"] + [entry["file"] for entry in expected["layers"]]
    for file in files:
        with Image.open(folder / file) as reference, Image.open(AVATAR / file) as candidate:
            if reference.size != candidate.size or reference.mode != candidate.mode:
                raise ValueError(f"Published image mode or size differs from source: {file}")
            if ImageChops.difference(reference, candidate).getbbox(alpha_only=False):
                raise ValueError(f"Published pixels differ from source: {file}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="regenerate in a temporary directory and compare")
    args = parser.parse_args()
    if args.verify:
        with tempfile.TemporaryDirectory(prefix="microalbert-export-") as temporary:
            folder = Path(temporary)
            export(folder)
            verify(folder)
    else:
        export(AVATAR)
    print(f"{len(LAYERS)} independent layers and neutral montage {'verified' if args.verify else 'exported'}")


if __name__ == "__main__":
    main()
