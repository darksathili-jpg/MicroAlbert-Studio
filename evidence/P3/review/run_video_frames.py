#!/usr/bin/env python3
"""Compose des planches à partir des trames décodées du pilote."""
import argparse
import io
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw


SCENE_TIMES = (0, 4, 7.18, 10.5, 16, 24.4, 26.5, 31.5, 36, 41.5, 47.5, 49, 50.1, 53, 55)


def extract(video, time, video_filter):
    frame = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-threads', '1', '-ss', f'{time:.3f}', '-i', str(video), '-map', '0:v:0',
        '-frames:v', '1', '-filter_threads', '1', '-vf', video_filter, '-f', 'image2pipe', '-vcodec', 'png', 'pipe:1',
    ])
    with Image.open(io.BytesIO(frame)) as image:
        return image.convert('RGB')


def compose(images, columns, destination):
    width, height = images[0][1].size
    rows = (len(images) + columns - 1) // columns
    strip = Image.new('RGB', (columns * width, rows * (height + 20)), '#101a27')
    text = ImageDraw.Draw(strip)
    for index, (time, image) in enumerate(images):
        row, column = divmod(index, columns)
        x, y = column * width, row * (height + 20)
        strip.paste(image, (x, y))
        text.text((x + 8, y + height + 3), f'{time:.3f} s', fill='#f7f4e8')
    strip.save(destination, quality=90)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('sync_reference', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    record = json.loads(args.sync_reference.read_text(encoding='utf-8'))
    x, y, width, height = record['roi']
    anchor = record['anchors'][1]['frame']
    timestamps = [index / record['fps'] for index in range(anchor - 5, anchor + 7)]
    args.destination.mkdir(parents=True, exist_ok=True)
    compose([(time, extract(args.video, time, 'scale=384:216')) for time in SCENE_TIMES], 3,
            args.destination / 'video-scenes.jpg')
    close_up = f'crop={width}:{height}:{x}:{y}:exact=1,scale=352:184:flags=lanczos'
    compose([(time, extract(args.video, time, close_up)) for time in timestamps], 4,
            args.destination / 'video-mouth-sequence.jpg')


if __name__ == '__main__':
    main()
