#!/usr/bin/env python3
"""Contrôle le côté réellement modifié dans les trames de clignement rendues."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from PIL import Image, ImageChops


ROOT = Path(__file__).resolve().parents[3]


def inspect(directory, engine):
    with Image.open(directory / f'{engine}-neutral.png') as image:
        neutral = image.convert('RGB')
    states = {}
    for eye in ('left', 'right'):
        with Image.open(directory / f'{engine}-blink-{eye}.png') as image:
            diff = ImageChops.difference(neutral, image.convert('RGB')).convert('L')
        midpoint = diff.width // 2
        left = sum(diff.crop((0, 0, midpoint, diff.height)).histogram()[8:])
        right = sum(diff.crop((midpoint, 0, diff.width, diff.height)).histogram()[8:])
        expected, opposite = (right, left) if eye == 'left' else (left, right)
        states[eye] = {
            'pixels modifiés moitié gauche': left,
            'pixels modifiés moitié droite': right,
            'côté anatomique correct': expected > 200 and expected > 4 * opposite,
        }
    return {'statut': 'PASS' if all(item['côté anatomique correct'] for item in states.values()) else 'FAIL',
            'clignements': states}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('engines', nargs='+', choices=['pixi', 'three'])
    args = cli.parse_args()
    directory = ROOT / 'evidence/P2'
    results = {}
    for engine in args.engines:
        targets = [directory / f'{engine}-{label}.png' for label in ('neutral', 'blink-left', 'blink-right')]
        if not all(path.is_file() for path in targets):
            results[engine] = {'statut': 'BLOCKED', 'motif': 'Captures extrêmes manquantes'}
            continue
        with tempfile.TemporaryDirectory(prefix='microalbert-eye-review-') as tmp:
            copy = Path(tmp)
            for target in targets:
                shutil.copy2(target, copy / target.name)
            baseline = inspect(copy, engine)
            shutil.copy2(targets[1], copy / targets[2].name)
            shutil.copy2(targets[2], copy / targets[1].name)
            swapped = inspect(copy, engine)
            for target in targets:
                shutil.copy2(target, copy / target.name)
            restored = inspect(copy, engine)
            restored_matches = all(path.read_bytes() == (copy / path.name).read_bytes() for path in targets)
        passed = baseline['statut'] == restored['statut'] == 'PASS' and swapped['statut'] == 'FAIL' and restored_matches
        results[engine] = {'statut': 'PASS' if passed else 'FAIL', 'témoin': baseline,
                           'trames inversées': swapped, 'restauration': restored,
                           'copie restaurée identique': restored_matches}
    print(json.dumps({
        'portée': 'Analyse de la moitié d’image effectivement modifiée, de gauche/droite de l’écran vers l’anatomie.',
        'moteurs': results,
    }, ensure_ascii=False, indent=2))
    return 0 if all(value['statut'] == 'PASS' for value in results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
