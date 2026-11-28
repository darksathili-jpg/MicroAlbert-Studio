"""Validate the structure and alpha of an editable V1 asset package."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

DEFAULT_MANIFEST = Path(__file__).resolve().parents[1] / "assets/avatar/manifest.json"
REQUIRED = {
    "torso", "neck", "hair-back", "ear-left", "ear-right", "face", "eye-left", "eye-right",
    "pupil-left", "pupil-right", "lid-left", "lid-right", "brow-left", "brow-right",
    "mouth", "upper-teeth", "lower-lip", "moustache", "hair-front",
}


def validate(manifest_path):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.resolve().parent
    width, height = (manifest["canvas"][axis] for axis in ("width", "height"))
    if any(type(size) is not int or size < 2048 for size in (width, height)):
        raise ValueError("Le canevas doit mesurer au moins 2048 × 2048.")
    layers = manifest["layers"]
    ids = {layer["id"] for layer in layers}
    if len(ids) != len(layers) or not REQUIRED.issubset(ids):
        raise ValueError(f"Identifiants en double ou calques manquants {sorted(REQUIRED - ids)}")
    parents = {layer["id"]: layer["parent"] for layer in layers}
    if any(parent is not None and parent not in ids for parent in parents.values()):
        raise ValueError("Un parent ne correspond à aucun calque.")
    for name in ids:
        visited = set()
        while name is not None:
            if name in visited:
                raise ValueError(f"Cycle de parenté pour {name}")
            visited.add(name)
            name = parents[name]
    z_values, hashes = set(), set()
    for layer in layers:
        name = layer["id"]
        if type(layer["z"]) is not int or layer["z"] in z_values:
            raise ValueError(f"Ordre ambigu pour {name}")
        z_values.add(layer["z"])
        pivot = layer["pivot"]
        if len(pivot) != 2 or any(type(value) not in (int, float) or not math.isfinite(value)
                                  or not 0 <= value <= 1 for value in pivot):
            raise ValueError(f"Pivot invalide pour {name}")
        if not all(layer[key] for key in ("motion", "provenance", "license")):
            raise ValueError(f"Métadonnées manquantes pour {name}")
        file = (root / layer["file"]).resolve()
        if not file.is_relative_to(root / "layers"):
            raise ValueError(f"Sortie hors du dossier des calques pour {name}")
        with Image.open(file) as image:
            if image.format != "PNG" or image.mode != "RGBA" or image.size != (width, height):
                raise ValueError(f"PNG RGBA de dimensions communes requis pour {name}")
            alpha = image.getchannel("A")
            if alpha.getextrema() != (0, 255) or alpha.getbbox() == (0, 0, width, height):
                raise ValueError(f"Calque vide ou absence de marge transparente pour {name}")
            digest = hashlib.sha256(image.tobytes()).hexdigest()
            if digest in hashes:
                raise ValueError(f"Pixels dupliqués dans {name}")
            hashes.add(digest)
        if hashlib.sha256(file.read_bytes()).hexdigest() != layer["sha256"]:
            raise ValueError(f"Empreinte du fichier incohérente pour {name}")
    source = ElementTree.parse(root / "microalbert.svg").getroot()
    if any(element.tag.rsplit("}", 1)[-1] == "image" for element in source.iter()):
        raise ValueError("La source SVG contient une image incorporée ou référencée.")
    with Image.open(root / "neutral.png") as neutral:
        if neutral.format != "PNG" or neutral.mode != "RGBA" or neutral.size != (width, height):
            raise ValueError("Montage neutre RGBA de dimensions communes requis.")
    return len(layers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    try:
        count = validate(args.manifest)
    except (AttributeError, KeyError, OSError, TypeError, ValueError, ElementTree.ParseError) as error:
        parser.exit(1, f"FAIL structure des actifs : {error}\n")
    print(f"PASS structure des actifs : {count} calques indépendants.")


if __name__ == "__main__":
    main()
