#!/usr/bin/env python3
"""Recalcule les métriques publiées depuis les CSV des deux moteurs."""
import csv
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
P2 = ROOT / 'evidence/P2'
ENGINES = ('pixi', 'three')


def p95(values):
    return sorted(values)[math.ceil(len(values) * .95) - 1]


def analyze(engine, declared):
    runs = {}
    with (P2 / f'{engine}-raw.csv').open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            run, position = int(row['run']), int(row['frame'])
            interval, submission = float(row['interval_ms']), float(row['draw_submit_ms'])
            events = runs.setdefault(run, [])
            if position != len(events) or not (math.isfinite(interval) and interval > 0
                                                and math.isfinite(submission) and submission >= 0):
                raise ValueError(f'Série irrégulière {engine}, répétition {run}, trame {position}')
            events.append((interval, submission))
    if sorted(runs) != [1, 2, 3] or len(declared['repetitions']) != 3:
        raise ValueError(f'Trois répétitions obligatoires pour {engine}')
    results = []
    for index, rows in sorted(runs.items()):
        intervals, submit = zip(*rows)
        estimated_fps = len(rows) * 1000 / sum(intervals)
        p95_interval = p95(intervals)
        p95_submit = p95(submit)
        long_interval_pct = 100 * sum(interval > 100 for interval in intervals) / len(rows)
        metrics = {'frameCount': len(rows), 'meanFps': round(estimated_fps, 3), 'p95IntervalMs': p95_interval,
                   'pctIntervalsOver100Ms': round(long_interval_pct, 3), 'p95DrawSubmitMs': round(p95_submit, 3)}
        expected = declared['repetitions'][index - 1]
        agrees = all(math.isclose(expected[name], value, rel_tol=0, abs_tol=.0005) for name, value in metrics.items())
        results.append({
            'répétition': index, 'métriques': metrics, 'durée échantillonnée ms': round(sum(intervals), 2),
            'correspond au rapport': agrees,
            'objectif 60 fps': estimated_fps >= 60 and p95_interval <= 20 and long_interval_pct < 1,
            'minimum 30 fps': estimated_fps >= 30 and p95_interval <= 40 and long_interval_pct < 1,
        })
    return results


def verify_inference():
    sample = json.loads((P2 / 'mediapipe-inference.json').read_text(encoding='utf-8'))
    observations = tuple(sample['inferenceMs'])
    if len(observations) != 30 or any(not math.isfinite(value) or value < 0 for value in observations):
        raise ValueError('Série interne MediaPipe invalide.')
    delay = p95(observations)
    passed = (delay == sample['p95InferenceMs'] and sample['count'] == 478 and sample['categories'] == 52
              and sample['blankFaceCount'] == 0 and not sample['external'] and not sample['errors'])
    return {'statut': 'PASS' if passed else 'FAIL', 'nombre d’appels': len(observations),
            'p95 interne ms': round(delay, 3), 'points': sample['count'], 'coefficients': sample['categories'],
            'visages trame vide': sample['blankFaceCount']}


def verify_static_dispersion():
    sample = json.loads((ROOT / 'evidence/P3/tracking-static/mediapipe-inference.json').read_text(encoding='utf-8'))
    expressions = sample['expressions']
    if len(expressions) != 30:
        raise ValueError('Trente expressions statiques attendues.')
    dispersion = {}
    for key in ('yaw', 'pitch', 'roll', 'jawOpen'):
        points = [row[key] for row in expressions]
        average = sum(points) / len(points)
        dispersion[key] = math.sqrt(sum((value - average) ** 2 for value in points) / (len(points) - 1))
    passed = all(math.isclose(value, sample['staticImageStdDev'][key], rel_tol=1e-10)
                 for key, value in dispersion.items())
    return {'statut': 'PASS' if passed else 'FAIL', 'écarts types': dispersion,
            'portée': 'Image publique fixe souriante. La gigue du visage neutre en webcam reste BLOCKED.'}


def main():
    if not (P2 / 'renderer-benchmark.json').is_file():
        print(json.dumps({'statut': 'BLOCKED', 'motif': 'Comparatif expérimental absent'}))
        return 2
    try:
        report = json.loads((P2 / 'renderer-benchmark.json').read_text(encoding='utf-8'))
        procedure = report['procedure']
        exact_protocol = (procedure['warm_ms'] == 10_000 and procedure['sample_ms'] == 60_000
                          and procedure['repeats'] == 3 and not procedure['witness']
                          and report['viewport'] == {'width': 1920, 'height': 1080})
        results = {engine: analyze(engine, report['engines'][engine]) for engine in ENGINES}
        inference = verify_inference()
        dispersion = verify_static_dispersion()
        passed = (exact_protocol and inference['statut'] == dispersion['statut'] == 'PASS'
                  and all(row['correspond au rapport'] for engine in results.values() for row in engine))
        reviewed = {
            'statut': 'PASS' if passed else 'FAIL',
            'portée': 'Recalcul des métriques de rendu du replay 1080p. Mesures locales Linux/SwiftShader.',
            'protocole retenu': exact_protocol,
            'aucune mesure mouvement-écran': 'GPU, périphériques physiques et Windows cible indisponibles.',
            'moteurs': results,
            'inférence MediaPipe interne sur image d’essai': inference,
            'dispersion MediaPipe sur image fixe': dispersion,
        }
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(json.dumps({'statut': 'FAIL', 'motif': str(error)}))
        return 1
    print(json.dumps(reviewed, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
