#!/usr/bin/env python3
"""Teste le routage anatomique et le rejet d'une valeur NaN dans le suivi."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[3]
TRACKER = Path('studio/tracking.mjs')
SWAP_TARGET = 'blinkLeft: value.eyeBlinkLeft, blinkRight: value.eyeBlinkRight'
SWAP_BINDINGS = 'blinkLeft: value.eyeBlinkRight, blinkRight: value.eyeBlinkLeft'
NODE_PROBE = '''
import assert from 'node:assert/strict';
import { mediapipeExpression, TrackingFilter } from './studio/tracking.mjs';
import { neutral } from './studio/replay.mjs';
const matrix = { data: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] };
const frame = (left, right) => ({
  facialTransformationMatrixes: [matrix],
  faceBlendshapes: [{ categories: [
    { categoryName: 'eyeBlinkLeft', score: left },
    { categoryName: 'eyeBlinkRight', score: right },
  ] }],
});
const left = mediapipeExpression(frame(0.82, 0.03));
const right = mediapipeExpression(frame(0.01, 0.76));
assert.deepEqual([left.blinkLeft, left.blinkRight], [0.82, 0.03], 'clignement gauche anatomique');
assert.deepEqual([right.blinkLeft, right.blinkRight], [0.01, 0.76], 'clignement droit anatomique');
console.log(JSON.stringify({ left: [left.blinkLeft, left.blinkRight], right: [right.blinkLeft, right.blinkRight] }));
const control = new TrackingFilter();
assert.equal(control.update({ ...neutral, yaw: 6, jawOpen: 0.2 }, 100), true);
const corrupted = process.env.MICROALBERT_REVIEW_NAN === '1';
const accepted = control.update({ ...neutral, yaw: corrupted ? NaN : -3, jawOpen: 0.8 }, 110);
const resultingFrame = control.sample(110);
const mapped = mediapipeExpression(frame(corrupted ? NaN : 0.1, 0.25));
console.log(JSON.stringify({accepted, yaw: resultingFrame.yaw, poseFinite: Number.isFinite(resultingFrame.yaw), mappedRejected: mapped === null}));
if (corrupted) {
  assert.equal(accepted, false, 'le filtre a accepté NaN');
  assert.equal(mapped, null, 'le mapping MediaPipe a accepté NaN');
  assert(Math.abs(resultingFrame.yaw - 6) < 0.00001, 'la valeur invalide a modifié le dernier état valide');
  process.exitCode = 23;
} else {
  assert.equal(accepted, true);
  assert(Number.isFinite(resultingFrame.yaw));
  assert.notEqual(mapped, null);
}
'''


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(path, nan=False):
    import os
    args = ['node', '--input-type=module']
    env = {**os.environ, 'MICROALBERT_REVIEW_NAN': '1' if nan else '0'}
    cmd = subprocess.run(args, cwd=path, input=NODE_PROBE, env=env, capture_output=True, text=True, check=False)
    return {'commande': args, 'NaN injecté': nan, 'code': cmd.returncode, 'stdout': cmd.stdout, 'stderr': cmd.stderr}


def main():
    source = ROOT / TRACKER
    if not source.is_file():
        print(json.dumps({'statut': 'BLOCKED', 'motif': f'{TRACKER} absent'}))
        return 2
    before = fingerprint(source)
    with tempfile.TemporaryDirectory(prefix='microalbert-tracking-review-') as tmp:
        copy = Path(tmp)
        shutil.copytree(ROOT / 'studio', copy / 'studio', ignore=shutil.ignore_patterns('local'))
        control = run(copy)
        nan = run(copy, nan=True)
        local = copy / TRACKER
        original = local.read_text(encoding='utf-8')
        if original.count(SWAP_TARGET) != 1:
            print(json.dumps({'statut': 'BLOCKED', 'motif': 'Point d’injection de l’inversion introuvable'}))
            return 2
        local.write_text(original.replace(SWAP_TARGET, SWAP_BINDINGS), encoding='utf-8')
        swap = run(copy)
        shutil.copy2(source, local)
        restored = run(copy)
        restored_hash = fingerprint(local)
    after = fingerprint(source)
    passed = (
        control['code'] == restored['code'] == 0
        and nan['code'] == 23
        and swap['code'] == 1 and 'clignement gauche anatomique' in swap['stderr']
        and before == restored_hash == after
    )
    print(json.dumps({
        'statut': 'PASS' if passed else 'FAIL',
        'portée': 'Convention anatomique dans l’adaptateur et rejet de paramètres non finis. Aucun flux webcam.',
        'témoin': control,
        'inversion des canaux': swap,
        'valeur non finie': nan,
        'restauration': restored,
        'sha256 source': {'initial': before, 'copie restaurée': restored_hash, 'source finale': after},
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
