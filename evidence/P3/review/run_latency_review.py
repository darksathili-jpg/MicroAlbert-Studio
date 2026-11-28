#!/usr/bin/env python3
"""Vérifie le seuil contractuel sur une série entièrement synthétique."""
import json
import math
from pathlib import Path
import tempfile


FLOOR_MS = 150
TARGET_MS = 100
DELAY_MS = 200


def validate(path):
    fixture = json.loads(path.read_text(encoding='utf-8'))
    if fixture.get('provenance') != 'synthétique, test du seuil':
        raise ValueError('Ce contrôle est réservé aux injections synthétiques.')
    delays = [display - movement for movement, display in fixture['eventsMs']]
    if not delays or any(not math.isfinite(value) or value < 0 for value in delays):
        raise ValueError('Série de latence invalide.')
    p95 = sorted(delays)[math.ceil(.95 * len(delays)) - 1]
    return {'statut': 'PASS' if p95 <= FLOOR_MS else 'FAIL', 'p95Ms synthétique': p95,
            'objectif atteint': p95 <= TARGET_MS, 'événements synthétiques': len(delays)}


def main():
    witness = {'provenance': 'synthétique, test du seuil',
               'eventsMs': [[movement, movement + 60] for movement in range(100, 30100, 1000)]}
    with tempfile.TemporaryDirectory(prefix='microalbert-latency-review-') as tmp:
        path = Path(tmp) / 'fixture.json'
        original = json.dumps(witness)
        path.write_text(original, encoding='utf-8')
        baseline = validate(path)
        witness['eventsMs'] = [[movement, display + DELAY_MS] for movement, display in witness['eventsMs']]
        path.write_text(json.dumps(witness), encoding='utf-8')
        delayed = validate(path)
        path.write_text(original, encoding='utf-8')
        restored = validate(path)
    passed = (baseline['statut'] == restored['statut'] == 'PASS' and delayed['statut'] == 'FAIL'
              and delayed['p95Ms synthétique'] - baseline['p95Ms synthétique'] == DELAY_MS)
    print(json.dumps({
        'statut': 'PASS' if passed else 'FAIL',
        'portée': 'Contrôle du seuil, données de test synthétiques uniquement.',
        'mesure réelle mouvement-écran': 'BLOCKED',
        'motif': 'Dispositif de mesure physique étalonné et poste Windows cible indisponibles.',
        'limite p95 ms': FLOOR_MS,
        'délai artificiel ms': DELAY_MS,
        'témoin': baseline,
        'latence injectée': delayed,
        'restauration': restored,
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
