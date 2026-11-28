#!/usr/bin/env python3
"""Injecte une planche et un calque opaque dans une copie des actifs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import Image


ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / 'assets/avatar'
BOARD = ROOT / 'references/A01-validee.png'


def fingerprint(directory):
    return {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(directory.rglob('*')) if path.is_file()}


def validate(path):
    command = [sys.executable, 'tools/check_avatar.py', str(path / 'manifest.json')]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    return {'commande': command, 'code': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr}


def reexport_check(copy):
    command = [sys.executable, 'tools/export_avatar.py', '--verify']
    run = subprocess.run(command, cwd=copy, capture_output=True, text=True, check=False)
    return {'commande': command, 'code': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr}


def update_layer_hash(manifest_path, target, layer_id):
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    layer = next(item for item in manifest['layers'] if item['id'] == layer_id)
    layer['sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def inject(board, size, target):
    canvas = Image.new('RGBA', size)
    with Image.open(board) as original:
        replacement = original.convert('RGBA')
    replacement.thumbnail((size[0] - 40, size[1] - 40))
    canvas.alpha_composite(replacement, ((size[0] - replacement.width) // 2, (size[1] - replacement.height) // 2))
    canvas.save(target)


def main():
    manifest_path = ASSETS / 'manifest.json'
    if not manifest_path.is_file():
        print(json.dumps({'statut': 'BLOCKED', 'motif': 'Manifeste des actifs P1 absent'}))
        return 2
    before = fingerprint(ASSETS)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    size = tuple(manifest['canvas'][axis] for axis in ('width', 'height'))
    layer_file = Path(next(layer['file'] for layer in manifest['layers'] if layer['id'] == 'face'))
    with tempfile.TemporaryDirectory(prefix='microalbert-layer-review-') as tmp:
        isolated = Path(tmp)
        copy = isolated / 'assets/avatar'
        shutil.copytree(ASSETS, copy)
        (isolated / 'tools').mkdir()
        shutil.copy2(ROOT / 'tools/export_avatar.py', isolated / 'tools/export_avatar.py')
        target = copy / layer_file
        control = validate(copy)
        source_control = reexport_check(isolated)
        shutil.copy2(BOARD, target)
        raw_board = validate(copy)
        inject(BOARD, size, target)
        compatible_board = validate(copy)
        update_layer_hash(copy / 'manifest.json', target, 'face')
        source_detected = reexport_check(isolated)
        shutil.copy2(manifest_path, copy / 'manifest.json')
        with Image.open(ASSETS / layer_file) as original:
            opaque = Image.new('RGBA', size, (30, 30, 30, 255))
            opaque.alpha_composite(original)
            opaque.save(target)
        opaque_layer = validate(copy)
        shutil.copy2(ASSETS / layer_file, target)
        restored = validate(copy)
        source_restored = reexport_check(isolated)
        copy_matches = before == fingerprint(copy)
    source_matches = before == fingerprint(ASSETS)
    passed = (control['code'] == restored['code'] == 0
              and raw_board['code'] == compatible_board['code'] == opaque_layer['code'] == 1
              and source_control['code'] == source_restored['code'] == 0
              and source_detected['code'] == 1 and 'Published pixels differ from source' in source_detected['stderr']
              and source_matches and copy_matches)
    print(json.dumps({
        'statut': 'PASS' if passed else 'FAIL',
        'portée': 'Sensibilité du contrôle de structure aux substitutions sur le calque face.',
        'calque testé': layer_file.as_posix(),
        'témoin': control,
        'réexport témoin': source_control,
        'planche A01 brute': raw_board,
        'planche A01 RGBA avec marge transparente': compatible_board,
        'calque RGBA opaque': opaque_layer,
        'planche repadée avec empreinte recalculée': source_detected,
        'restauration': restored,
        'réexport après restauration': source_restored,
        'copie restaurée identique': copy_matches,
        'source identique': source_matches,
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
