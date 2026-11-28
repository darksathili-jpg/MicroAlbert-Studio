#!/usr/bin/env python3
"""Vérifie que la recette A/V rejette un vrai décalage de 200 ms dans le MP4."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[3]


def capture(command):
    process = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    return {'commande': command, 'code': process.returncode, 'stdout': process.stdout, 'stderr': process.stderr}


def run_gate(video, evidence, report):
    observation = capture([sys.executable, 'tools/pilot_sync.py', '--video', str(video), '--evidence', str(evidence), '--report', str(report)])
    if report.is_file():
        observation['rapport'] = json.loads(report.read_text(encoding='utf-8'))
    return observation


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, default=ROOT / 'evidence/P3')
    args = parser.parse_args()
    video, evidence = args.video.resolve(), args.evidence.resolve()
    if not video.is_file() or not (ROOT / 'tools/pilot_sync.py').is_file():
        print(json.dumps({'statut': 'BLOCKED', 'motif': 'Vidéo témoin ou recette de synchronisation absente'}))
        return 2
    before = digest(video)
    with tempfile.TemporaryDirectory(prefix='microalbert-audio-review-') as tmp:
        directory = Path(tmp)
        baseline = directory / 'source.mp4'
        shifted = directory / 'retard.mp4'
        shutil.copy2(video, baseline)
        probe = capture(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(baseline)])
        metadata = json.loads(probe['stdout']) if probe['code'] == 0 else {}
        streams = {stream['codec_type']: stream for stream in metadata.get('streams', [])}
        video_stream = streams.get('video', {})
        correct_media = (metadata.get('format', {}).get('duration') == '60.000000'
                         and all(video_stream.get(key) == value for key, value in {
                             'width': 1920, 'height': 1080, 'avg_frame_rate': '30/1', 'nb_frames': '1800',
                         }.items()) and 'audio' in streams)
        control = run_gate(baseline, evidence, directory / 'control.json')
        mutation = capture(['ffmpeg', '-v', 'error', '-i', str(baseline), '-map', '0:v:0', '-map', '0:a:0',
                            '-c:v', 'copy', '-af', 'adelay=200:all=1', '-c:a', 'aac', '-t', '60', str(shifted)])
        injected = run_gate(shifted, evidence, directory / 'injected.json') if mutation['code'] == 0 else None
        shifted.unlink(missing_ok=True)
        restored = run_gate(baseline, evidence, directory / 'restored.json')
        restored_hash = digest(baseline)
    after = digest(video)
    clean = control.get('rapport', {})
    delayed = injected.get('rapport', {}) if injected is not None else {}
    clean_offsets = {event['referenceAudioMs']: event['audioMinusMouthMs']
                     for event in clean.get('events', []) if event['measurable']}
    differences = [event['audioMinusMouthMs'] - clean_offsets[event['referenceAudioMs']]
                   for event in delayed.get('events', [])
                   if event['measurable'] and event['referenceAudioMs'] in clean_offsets]
    shift = round(statistics.median(differences), 3) if differences else None
    passed = (correct_media and control['code'] == restored['code'] == 0 and injected is not None
              and injected['code'] == 1 and delayed.get('status') == 'FAIL' and len(differences) >= 3
              and 185 <= shift <= 215 and before == restored_hash == after)
    print(json.dumps({
        'statut': 'PASS' if passed else 'FAIL',
        'portée': 'Décalage de piste audio sur copie du MP4. Voix synthétique uniquement.',
        'récapitulatif FFprobe': probe,
        'format 1080p30, 60 s et piste audio': correct_media,
        'variation médiane mesurée en ms': shift,
        'témoin': control,
        'mutation FFmpeg': mutation,
        'décalage injecté': injected,
        'restauration': restored,
        'sha256 vidéo': {'initial': before, 'copie restaurée': restored_hash, 'source finale': after},
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
