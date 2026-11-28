"""Measure synthetic pilot lip sync from decoded audio and visible mouth motion."""

import argparse
import base64
import json
import subprocess
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

SEARCH_MS = 400
LIMIT_MS = 80
AUDIO_WINDOW_MS = 200
VIDEO_HALO = 4
FEATURE_SIZE = (48, 32)


def image_feature(image, roi):
    x, y, width, height = roi
    return np.asarray(image.crop((x, y, x + width, y + height)).convert("L").resize(
        FEATURE_SIZE, Image.Resampling.BOX,
    ))


def pack_features(features):
    return base64.b64encode(zlib.compress(np.asarray(features, dtype=np.uint8).tobytes())).decode()


def unpack_features(blob):
    width, height = FEATURE_SIZE
    return np.frombuffer(zlib.decompress(base64.b64decode(blob)), dtype=np.uint8).reshape(
        2 * VIDEO_HALO + 1, height, width,
    )


def run_capture(*args):
    return subprocess.check_output(args)


def frame_timestamps(path, stream):
    data = run_capture(
        "ffprobe", "-v", "error", "-select_streams", stream, "-show_frames",
        "-show_entries", "frame=best_effort_timestamp_time", "-of", "json", str(path),
    )
    return np.asarray([
        float(frame["best_effort_timestamp_time"]) * 1000
        for frame in json.loads(data)["frames"]
    ])


def decode_audio(path, sample_rate):
    return np.frombuffer(run_capture(
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
        "-map", "0:a:0", "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "pipe:1",
    ), dtype="<i2").astype(np.float64)


def decode_video(path, roi):
    x, y, width, height = roi
    feature_width, feature_height = FEATURE_SIZE
    return np.frombuffer(run_capture(
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2", "-i", str(path),
        "-map", "0:v:0", "-vf",
        f"crop={width}:{height}:{x}:{y}:exact=1,scale={feature_width}:{feature_height}:flags=area,format=gray",
        "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1",
    ), dtype=np.uint8).reshape(-1, feature_height, feature_width)


def match_audio(expected, actual, sample_rate, time_ms, first_pts_ms):
    center = round(time_ms * sample_rate / 1000)
    half_width = round(AUDIO_WINDOW_MS * sample_rate / 2000)
    search_width = round(SEARCH_MS * sample_rate / 1000)
    stamp = round(first_pts_ms * sample_rate / 1000)
    template = expected[center - half_width:center + half_width].copy()
    template -= template.mean()
    template_norm = np.linalg.norm(template)
    search_start = center - stamp - half_width - search_width
    region = actual[search_start:search_start + 2 * (half_width + search_width)]
    if search_start < 0 or len(region) != 2 * (half_width + search_width) or template_norm < 1:
        raise ValueError("Fenêtre acoustique insuffisante pour mesurer l’événement.")

    # FFT computes all sliding cross-correlations in the local search window.
    fft_size = 1 << (len(template) + len(region) - 2).bit_length()
    products = np.fft.rfft(region, fft_size) * np.fft.rfft(template[::-1], fft_size)
    numerator = np.fft.irfft(products, fft_size)[len(template) - 1:len(region)]
    cumsum = np.insert(np.cumsum(region), 0, 0.0)
    cumsum_squares = np.insert(np.cumsum(region ** 2), 0, 0.0)
    count = len(template)
    means = cumsum[count:] - cumsum[:-count]
    energy = cumsum_squares[count:] - cumsum_squares[:-count] - means ** 2 / count
    similarity = numerator / (template_norm * np.sqrt(np.maximum(energy, 1.0)))
    index = int(np.argmax(similarity))
    return first_pts_ms + (search_start + index + half_width) * 1000 / sample_rate, float(similarity[index])


def match_video(expected, actual, timestamps, nominal_ms):
    first = max(VIDEO_HALO, int(np.searchsorted(timestamps, nominal_ms - SEARCH_MS)))
    stop = min(len(timestamps) - VIDEO_HALO, int(np.searchsorted(timestamps, nominal_ms + SEARCH_MS)))
    if stop <= first:
        raise ValueError("Fenêtre vidéo insuffisante pour mesurer l’événement.")
    template = expected.astype(np.int16)
    scores = np.asarray([
        np.abs(actual[index - VIDEO_HALO:index + VIDEO_HALO + 1] - template).mean()
        for index in range(first, stop)
    ])
    best = int(np.argmin(scores))
    distant = scores[np.abs(np.arange(len(scores)) - best) > 2]
    margin = float(distant.min() - scores[best]) if distant.size else 0.0
    return float(timestamps[first + best]), float(scores[best]), margin


def synced_events(video, evidence):
    metadata = json.loads((evidence / "speech.json").read_text(encoding="utf-8"))
    reference = json.loads((evidence / "sync-reference.json").read_text(encoding="utf-8"))
    sample_rate = metadata["sampleRate"]
    expected_audio = decode_audio(evidence / "speech.flac", sample_rate)
    actual_audio = decode_audio(video, sample_rate)
    audio_pts = frame_timestamps(video, "a:0")
    video_pts = frame_timestamps(video, "v:0")
    actual_video = decode_video(video, reference["roi"])
    if not len(audio_pts) or len(video_pts) != len(actual_video) or np.any(np.diff(video_pts) <= 0):
        raise ValueError("Horodatages PTS manquants ou incohérents.")
    if len(reference["anchors"]) < 3:
        raise ValueError("Trois événements visuels au minimum sont requis.")
    entries = []
    for anchor in reference["anchors"]:
        phoneme_ms = anchor["phonemeCenterMs"]
        render_ms = anchor["renderMs"]
        video_ms, video_error, video_margin = match_video(
            unpack_features(anchor["imageFeatures"]), actual_video, video_pts, render_ms,
        )
        audio_ms, audio_correlation = match_audio(
            expected_audio, actual_audio, sample_rate, phoneme_ms, audio_pts[0],
        )
        # A/V delta is actual acoustic cue time minus actual rendered mouth cue time.
        delta = audio_ms - video_ms
        measurable = audio_correlation >= .70 and video_error <= 12 and video_margin >= .20
        entries.append({
            "phoneme": anchor["ipa"],
            "referenceAudioMs": phoneme_ms, "referenceRenderMs": render_ms,
            "audioPtsMs": round(audio_ms, 3), "mouthPtsMs": round(video_ms, 3),
            "audioMinusMouthMs": round(delta, 3),
            "audioCorrelation": round(audio_correlation, 4),
            "meanImageError": round(video_error, 4),
            "imageMatchMargin": round(video_margin, 4),
            "measurable": measurable,
            "status": "PASS" if measurable and abs(delta) <= LIMIT_MS else "FAIL",
        })
    return {
        "status": "PASS" if all(event["status"] == "PASS" for event in entries) else "FAIL",
        "method": "corrélation de forme d’onde et recherche de la déformation visible de la bouche dans les trames décodées, PTS indépendants",
        "stream": str(video),
        "limitMs": LIMIT_MS, "searchRangeMs": SEARCH_MS,
        "maxAbsOffsetMs": max(abs(result["audioMinusMouthMs"]) for result in entries),
        "events": entries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--evidence", type=Path, default=Path("evidence/P3"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        result = synced_events(args.video, args.evidence)
    except (OSError, ValueError, KeyError, zlib.error, subprocess.CalledProcessError) as error:
        result = {"status": "FAIL", "stream": str(args.video), "error": str(error)}
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
